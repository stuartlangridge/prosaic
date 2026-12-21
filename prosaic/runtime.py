"""Per-run Docker resource management for Prosaic.

This initial runtime layer manages the private network and Ollama adapter.
OpenCode and rootless DIND lifecycle management are added in subsequent
implementation stages.
"""

import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path


ADAPTER_PORT = 18473
ADAPTER_ALIAS = "prosaic-adapter"
DEFAULT_ADAPTER_IMAGE = "prosaic-adapter:dev"
DEFAULT_OLLAMA_URL = "http://host.docker.internal:11434"

RUN_ID_PATTERN = re.compile(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}")


class RuntimeErrorBase(RuntimeError):
    """Base exception for runtime failures."""


class DockerCommandError(RuntimeErrorBase):
    """A Docker CLI operation failed."""


class ReadinessError(RuntimeErrorBase):
    """A runtime component failed a readiness check."""


class Runtime:
    def __init__(self, project: Path, run_id: str, settings: dict | None = None):
        self.project = Path(project).resolve()
        self.run_id = run_id

        if not RUN_ID_PATTERN.fullmatch(run_id):
            raise ValueError(f"Invalid Prosaic run ID: {run_id}")

        self.settings = settings or {}
        self.ollama_settings = self.settings.get("ollama", {})
        self.image_settings = self.settings.get("images", {})
        self.execution_settings = self.settings.get("execution", {})

        self.ollama_url = self.ollama_settings.get(
            "url", DEFAULT_OLLAMA_URL
        ).rstrip("/")

        if not self.ollama_url.startswith("http://"):
            raise ValueError(
                "The adapter currently requires an HTTP Ollama URL"
            )

        self.adapter_image = self.image_settings.get(
            "adapter", DEFAULT_ADAPTER_IMAGE
        )

        self.readiness_timeout = int(
            self.execution_settings.get(
                "readiness_timeout",
                os.environ.get("PROSAIC_READINESS_TIMEOUT", "180"),
            )
        )

        self.retry_interval = float(
            self.execution_settings.get(
                "readiness_interval",
                os.environ.get("PROSAIC_READINESS_INTERVAL", "2"),
            )
        )

        if self.readiness_timeout <= 0 or self.retry_interval <= 0:
            raise ValueError("Readiness timeout and interval must be positive")

        self.network_name = f"prosaic-{run_id}-network"
        self.adapter_name = f"prosaic-{run_id}-adapter"

        self.run_directory = (
            self.project / "worklog" / "runs" / run_id
        )
        self.run_directory.mkdir(parents=True, exist_ok=True)

        self.metadata_path = self.run_directory / "runtime.json"
        self.log_path = self.run_directory / "runtime.log"

        self.metadata = {
            "run_id": run_id,
            "network": self.network_name,
            "adapter": self.adapter_name,
            "adapter_image": self.adapter_image,
            "adapter_url": f"http://{ADAPTER_ALIAS}:{ADAPTER_PORT}",
            "status": "initializing",
        }

    def log(self, message: str) -> None:
        from datetime import datetime, timezone

        timestamp = datetime.now(timezone.utc).isoformat()
        line = f"{timestamp} {message}"
        print(line, flush=True)

        with self.log_path.open("a", encoding="utf-8") as stream:
            stream.write(line + "\n")

    def save_metadata(self) -> None:
        temporary = self.metadata_path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(self.metadata, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, self.metadata_path)

    def docker(self, *arguments: str, check: bool = True) -> str:
        command = ["docker", *arguments]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=60,
        )

        if check and result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip()
            raise DockerCommandError(
                f"Docker command failed ({' '.join(command[:4])}): "
                f"{detail}"
            )

        return result.stdout.strip()

    def create_network(self) -> None:
        self.log(f"Creating private network {self.network_name}")

        self.docker(
            "network", "create",
            "--label", "prosaic.managed=true",
            "--label", f"prosaic.run_id={self.run_id}",
            self.network_name,
        )

        self.metadata["network_created"] = True
        self.save_metadata()

    def start_adapter(self) -> None:
        self.log(f"Starting adapter using {self.adapter_image}")

        self.docker(
            "run", "--detach",
            "--name", self.adapter_name,
            "--label", "prosaic.managed=true",
            "--label", f"prosaic.run_id={self.run_id}",
            "--network", self.network_name,
            "--network-alias", ADAPTER_ALIAS,
            "--add-host", "host.docker.internal:host-gateway",
            "--env", f"OLLAMA_URL={self.ollama_url}",
            "--env", f"PROSAIC_ADAPTER_PORT={ADAPTER_PORT}",
            self.adapter_image,
        )

        self.metadata["adapter_created"] = True
        self.save_metadata()

    def adapter_python(self, script: str, payload: dict | None = None) -> dict:
        """Run a small HTTP probe inside the adapter container."""

        encoded = json.dumps(payload or {})

        wrapper = (
            "import json,urllib.request;"
            f"payload=json.loads({encoded!r});"
            + script
        )

        output = self.docker(
            "exec", self.adapter_name,
            "python3", "-c", wrapper,
        )

        try:
            return json.loads(output)
        except json.JSONDecodeError as exc:
            raise ReadinessError(
                f"Adapter returned invalid JSON: {output[:300]}"
            ) from exc

    def check_adapter_health(self) -> dict:
        return self.adapter_python(
            "r=urllib.request.urlopen("
            "'http://127.0.0.1:18473/health',timeout=3);"
            "print(r.read().decode())"
        )

    def check_ollama(self) -> dict:
        return self.adapter_python(
            "r=urllib.request.urlopen("
            "'http://127.0.0.1:18473/api/tags',timeout=10);"
            "print(r.read().decode())"
        )

    def check_model(self, model: str) -> dict:
        return self.adapter_python(
            "req=urllib.request.Request("
            "'http://127.0.0.1:18473/api/show',"
            "data=json.dumps({'model':payload['model']}).encode(),"
            "headers={'Content-Type':'application/json'},"
            "method='POST');"
            "r=urllib.request.urlopen(req,timeout=30);"
            "print(r.read().decode())",
            {"model": model},
        )

    def wait_for(self, layer: str, operation):
        deadline = time.monotonic() + self.readiness_timeout
        last_error = None

        self.log(
            f"Waiting for {layer} "
            f"(timeout {self.readiness_timeout}s)"
        )

        while time.monotonic() < deadline:
            try:
                if layer == "rootless DIND TLS/API":
                    state = self.docker(
                        "inspect", "--format", "{{.State.Status}}",
                        self.dind_name, check=False,
                    )
                    if state and state != "running":
                        logs = self.docker(
                            "logs", self.dind_name, check=False,
                        )
                        raise ReadinessError(
                            f"DIND container stopped (state={state}). "
                            f"Container logs:\\n{logs}"
                        )

                result = operation()
                self.log(f"{layer}: ready")
                return result
            except Exception as exc:
                last_error = exc
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                time.sleep(min(self.retry_interval, remaining))

        raise ReadinessError(
            f"{layer} did not become ready within "
            f"{self.readiness_timeout}s. Last error: {last_error}"
        ) from last_error

    def verify_model(self, model: str) -> dict:
        if not isinstance(model, str) or not model.startswith("ollama/"):
            raise ValueError(
                "Prosaic only supports local Ollama models"
            )

        ollama_model = model[len("ollama/"):]

        if not ollama_model:
            raise ValueError("Ollama model name is empty")

        tags = self.wait_for("Ollama connectivity", self.check_ollama)

        available = [
            item.get("name", "")
            for item in tags.get("models", [])
        ]

        if ollama_model not in available:
            raise ReadinessError(
                f"Configured model '{ollama_model}' is not installed. "
                f"Available models: {', '.join(available) or 'none'}"
            )

        self.log(f"Checking model details for {ollama_model}")

        details = self.wait_for(
            f"Ollama model {ollama_model}",
            lambda: self.check_model(ollama_model),
        )

        self.metadata["model"] = model
        self.metadata["model_verified"] = True
        self.save_metadata()

        return details

    def start(self, model: str) -> dict:
        """Create the private network and adapter, then verify readiness."""

        try:
            self.create_network()
            self.start_adapter()

            self.wait_for(
                "adapter health",
                self.check_adapter_health,
            )

            self.verify_model(model)

            self.metadata["status"] = "adapter_ready"
            self.save_metadata()

            self.log("Adapter runtime is ready")

            return dict(self.metadata)

        except Exception:
            self.metadata["status"] = "failed"
            self.save_metadata()
            raise

    def create_volume(self, name: str) -> None:
        self.docker(
            "volume", "create",
            "--label", "prosaic.managed=true",
            "--label", f"prosaic.run_id={self.run_id}",
            name,
        )

    def start_dind(self) -> None:
        """Start this run's isolated rootless Docker daemon."""

        self.dind_name = f"prosaic-{self.run_id}-dind"
        self.dind_image = self.image_settings.get(
            "docker", "docker:dind-rootless"
        )
        self.certs_volume = f"prosaic-{self.run_id}-dind-certs"
        self.data_volume = f"prosaic-{self.run_id}-dind-data"

        (self.project / "source").mkdir(parents=True, exist_ok=True)
        (self.project / "worklog").mkdir(parents=True, exist_ok=True)

        self.log("Creating per-run DIND certificate and data volumes")
        self.create_volume(self.certs_volume)
        self.create_volume(self.data_volume)

        self.log(f"Starting rootless DIND using {self.dind_image}")

        self.docker(
            "run", "--detach",
            "--name", self.dind_name,
            "--label", "prosaic.managed=true",
            "--label", f"prosaic.run_id={self.run_id}",
            "--network", self.network_name,
            "--network-alias", "docker",
            "--tmpfs", "/run",
            "--tmpfs", "/run/user:rw,nosuid,nodev,mode=755,uid=1000,gid=1000",
            "--tmpfs", "/run/lock",
            "--tmpfs", "/tmp",
            "--device", "/dev/fuse",
            "--device", "/dev/net/tun",
            "--cap-add", "SYS_ADMIN",
            "--security-opt", "seccomp=unconfined",
            "--security-opt", "apparmor=rootlesskit",
            "--security-opt", "systempaths=unconfined",
            "--mount",
            f"type=volume,src={self.certs_volume},dst=/certs",
            "--mount",
            f"type=volume,src={self.data_volume},"
            "dst=/home/rootless/.local/share/docker",
            "--mount",
            f"type=bind,src={self.project / 'source'},dst=/src",
            "--mount",
            f"type=bind,src={self.project / 'worklog'},dst=/doc",
            "--env", "DOCKER_TLS_CERTDIR=/certs",
            "--env", "DOCKER_TLS_SAN=DNS:docker",
            self.dind_image,
        )

        self.metadata["dind"] = self.dind_name
        self.metadata["dind_certs_volume"] = self.certs_volume
        self.metadata["dind_data_volume"] = self.data_volume
        self.metadata["dind_created"] = True
        self.save_metadata()

    def check_dind(self) -> dict:
        """Verify the DIND daemon through its TLS endpoint."""

        output = self.docker(
            "exec",
            "--env", "DOCKER_HOST=tcp://docker:2376",
            "--env", "DOCKER_TLS_VERIFY=1",
            "--env", "DOCKER_CERT_PATH=/certs/client",
            self.dind_name,
            "docker", "info", "--format",
            "{{json .ServerVersion}}",
        )

        return {"server_version": json.loads(output)}

    def wait_for_dind(self) -> dict:
        return self.wait_for("rootless DIND TLS/API", self.check_dind)

    def start_opencode(self, model: str) -> None:
        """Start OpenCode on this run's private network."""

        from prosaic.opencode_config import build_opencode_environment

        if not hasattr(self, "dind_name"):
            raise RuntimeErrorBase("DIND must be started before OpenCode")
        if not hasattr(self, "certs_volume"):
            raise RuntimeErrorBase("DIND certificate volume is missing")

        self.opencode_name = f"prosaic-{self.run_id}-opencode"
        self.opencode_image = self.image_settings.get(
            "agent", "prosaic-opencode:dev"
        )

        environment = build_opencode_environment(
            f"http://{ADAPTER_ALIAS}:{ADAPTER_PORT}",
            model,
        )

        self.log(f"Starting OpenCode using {self.opencode_image}")

        arguments = [
            "run", "--detach",
            "--name", self.opencode_name,
            "--label", "prosaic.managed=true",
            "--label", f"prosaic.run_id={self.run_id}",
            "--network", self.network_name,
            "--workdir", "/src",
            "--mount",
            f"type=bind,src={self.project / 'source'},dst=/src",
            "--mount",
            f"type=bind,src={self.project / 'worklog'},dst=/doc",
            "--mount",
            f"type=volume,src={self.certs_volume},"
            "dst=/run/prosaic-docker-certs,readonly",
            "--env", "DOCKER_HOST=tcp://docker:2376",
            "--env", "DOCKER_TLS_VERIFY=1",
            "--env", "DOCKER_CERT_PATH=/run/prosaic-docker-certs/client",
        ]

        for key, value in environment.items():
            arguments.extend(["--env", f"{key}={value}"])

        arguments.extend([
            "--entrypoint", "/bin/sh",
            self.opencode_image,
            "-c", "while :; do sleep 3600; done",
        ])

        self.docker(*arguments)

        self.metadata["opencode"] = self.opencode_name
        self.metadata["opencode_image"] = self.opencode_image
        self.metadata["opencode_created"] = True
        self.save_metadata()

    def check_opencode(self) -> dict:
        """Verify OpenCode is running and can reach its private DIND daemon."""

        state = self.docker(
            "inspect", "--format", "{{.State.Status}}",
            self.opencode_name, check=False,
        )
        if state != "running":
            logs = self.docker("logs", self.opencode_name, check=False)
            raise ReadinessError(
                f"OpenCode container stopped (state={state}). "
                f"Container logs:\\n{logs}"
            )

        version = self.docker(
            "exec", self.opencode_name, "opencode", "--version"
        )
        docker_version = self.docker(
            "exec", self.opencode_name,
            "docker", "info", "--format", "{{.ServerVersion}}",
        )

        return {
            "opencode_version": version,
            "dind_server_version": docker_version,
        }

    def wait_for_opencode(self) -> dict:
        return self.wait_for("OpenCode container and DIND connection",
                             self.check_opencode)

    def check_opencode_model(self, model: str) -> dict:
        """Check that OpenCode's catalogue contains the configured model."""

        if not isinstance(model, str) or not model.startswith("ollama/"):
            raise ValueError("Prosaic only supports local Ollama models")

        output = self.docker(
            "exec", self.opencode_name,
            "opencode", "models",
        )
        available = {
            line.strip()
            for line in output.splitlines()
            if line.strip()
        }

        if model not in available:
            raise ReadinessError(
                f"OpenCode model catalogue does not contain '{model}'"
            )

        return {"model": model}

    def wait_for_opencode_model(self, model: str) -> dict:
        return self.wait_for(
            f"OpenCode model discovery ({model})",
            lambda: self.check_opencode_model(model),
        )

    def execute_opencode(
        self,
        role: str,
        prompt: str,
        model: str,
        attempt_number: int,
        timeout: int | None = None,
        context: int | None = None,
        temperature: float | None = None,
        iteration_number: int | None = None,
    ) -> dict:
        """Run one role prompt with its own inference settings."""

        import time
        from prosaic.opencode_config import build_opencode_environment

        if role not in ("analyst", "coder", "reviewer"):
            raise ValueError(f"Unknown Prosaic role: {role}")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("OpenCode prompt must not be empty")
        if not isinstance(model, str) or not model.startswith("ollama/"):
            raise ValueError("Prosaic only supports local Ollama models")
        if isinstance(attempt_number, bool) or not isinstance(attempt_number, int) or attempt_number < 1:
            raise ValueError("attempt_number must be a positive integer")
        if iteration_number is not None and (
            isinstance(iteration_number, bool)
            or not isinstance(iteration_number, int)
            or iteration_number < 1
        ):
            raise ValueError("iteration_number must be a positive integer")

        if timeout is None:
            timeout = int(self.execution_settings.get("timeout", 14400))
        if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
            raise ValueError("Execution timeout must be a positive integer")

        adapter_url = f"http://{ADAPTER_ALIAS}:{ADAPTER_PORT}"
        role_environment = build_opencode_environment(
            adapter_url,
            model,
            context=context,
            temperature=temperature,
        )
        config_environment = role_environment["OPENCODE_CONFIG_CONTENT"]

        # Passing the opencode config in the environment to the
        # opencode run command doesn't work, because we started
        # an opencode server and it is the server's config that
        # matters. So we copy the config in to one of the files
        # that opencode looks in to get its config (see docs at
        # https://opencode.ai/docs/config/) and then reread the
        # config with opencode reload before doing the real run
        # command.

        self.log(f"OpenCode passed config "
            f"for {role}:\n{config_environment}")

        # copy config in
        config_path_in_container = "/root/.config/opencode/opencode.json"
        subprocess.run([
                "docker", "exec", "-i",
                self.opencode_name,
                "sh", "-c",
                f"cat > {config_path_in_container}",
            ],
            input=config_environment,
            text=True,
            check=True,
        )

        # and reload it
        subprocess.run(
            ["docker", "exec", self.opencode_name, "opencode", "reload"],
            check=True,
        )

        # and now actually tell opencode to do the work
        command = [
            "docker", "exec",
            "--env", f"OPENCODE_CONFIG_CONTENT={config_environment}",
            "--workdir", "/src",
            self.opencode_name,
            "opencode", "run",
            "--agent", role,
            "--model", model,
            prompt,
        ]

        self.log(
            f"Starting OpenCode role {role}, attempt {attempt_number} "
            f"(timeout {timeout}s)"
        )

        started = time.monotonic()
        timed_out = False

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            returncode = result.returncode
            stdout = result.stdout or ""
            stderr = result.stderr or ""

        except subprocess.TimeoutExpired as exc:
            timed_out = True
            returncode = None
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""

            if isinstance(stdout, bytes):
                stdout = stdout.decode("utf-8", errors="replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode("utf-8", errors="replace")

        duration = time.monotonic() - started

        log_stem = f"{role}-{attempt_number:02d}"
        if iteration_number is not None:
            log_stem += f"-iteration-{iteration_number:02d}"

        stdout_path = self.run_directory / f"{log_stem}.stdout.log"
        stderr_path = self.run_directory / f"{log_stem}.stderr.log"

        stdout_path.write_text(stdout, encoding="utf-8")
        stderr_path.write_text(stderr, encoding="utf-8")

        self.log(
            f"OpenCode role {role}, attempt {attempt_number} finished: "
            f"exit={returncode}, timed_out={timed_out}, "
            f"duration={duration:.1f}s"
        )

        return {
            "role": role,
            "attempt_number": attempt_number,
            "iteration_number": iteration_number,
            "returncode": returncode,
            "timed_out": timed_out,
            "duration_seconds": duration,
            "stdout": stdout,
            "stderr": stderr,
            "stdout_log": str(stdout_path),
            "stderr_log": str(stderr_path),
        }

    def _resource_labels(self, resource_type: str, name: str) -> dict:
        if resource_type == "container":
            output = self.docker(
                "inspect", "--format",
                "{{json .Config.Labels}}",
                name,
                check=False,
            )
        elif resource_type == "network":
            output = self.docker(
                "network", "inspect", "--format",
                "{{json .Labels}}",
                name,
                check=False,
            )
        else:
            output = self.docker(
                "volume", "inspect", "--format",
                "{{json .Labels}}",
                name,
                check=False,
            )

        if not output:
            return {}

        try:
            return json.loads(output)
        except json.JSONDecodeError:
            return {}

    def cleanup(self) -> None:
        """Remove only resources bearing this run's ownership label."""

        self.log("Cleaning up runtime resources")

        labels = {
            "prosaic.managed": "true",
            "prosaic.run_id": self.run_id,
        }

        container_names = [self.adapter_name]
        if hasattr(self, "dind_name"):
            container_names.insert(0, self.dind_name)
        if hasattr(self, "opencode_name"):
            container_names.insert(0, self.opencode_name)

        for name in container_names:
            actual = self._resource_labels("container", name)

            if actual and all(
                actual.get(key) == value
                for key, value in labels.items()
            ):
                if name == self.adapter_name:
                    try:
                        adapter_logs = self.docker(
                            "logs", "--timestamps", name, check=False
                        )
                        adapter_log_path = self.run_directory / "adapter.log"
                        adapter_log_path.write_text(
                            adapter_logs or "", encoding="utf-8"
                        )
                        self.log(
                            f"Saved adapter diagnostics to {adapter_log_path}"
                        )
                    except Exception as exc:
                        self.log(
                            f"Could not save adapter diagnostics: {exc}"
                        )
                self.docker("rm", "--force", name, check=False)
                self.log(f"Removed container {name}")

        for volume_name in (
            getattr(self, "certs_volume", None),
            getattr(self, "data_volume", None),
        ):
            if not volume_name:
                continue
            actual = self._resource_labels("volume", volume_name)
            if actual and all(
                actual.get(key) == value
                for key, value in labels.items()
            ):
                self.docker("volume", "rm", volume_name, check=False)
                self.log(f"Removed volume {volume_name}")

        actual = self._resource_labels("network", self.network_name)

        if actual and all(
            actual.get(key) == value
            for key, value in labels.items()
        ):
            self.docker("network", "rm", self.network_name, check=False)
            self.log(f"Removed network {self.network_name}")

        self.metadata["status"] = "cleaned"
        self.save_metadata()
