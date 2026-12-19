import unittest

from prosaic.runner import WorkflowError, parse_coder_status


class CoderStatusParserTests(unittest.TestCase):
    def test_accepts_continue(self):
        self.assertEqual(
            parse_coder_status(
                "Test evidence\nPROSAIC_CODER_STATUS: continue\n"
            ),
            "continue",
        )

    def test_accepts_ready_for_review(self):
        self.assertEqual(
            parse_coder_status(
                "Test evidence\n"
                "PROSAIC_CODER_STATUS: ready_for_review\n"
            ),
            "ready_for_review",
        )

    def test_rejects_missing_marker(self):
        with self.assertRaises(WorkflowError):
            parse_coder_status("Test evidence; no status.")

    def test_rejects_duplicate_markers(self):
        with self.assertRaises(WorkflowError):
            parse_coder_status(
                "PROSAIC_CODER_STATUS: continue\n"
                "PROSAIC_CODER_STATUS: ready_for_review\n"
            )

    def test_rejects_marker_not_on_final_nonempty_line(self):
        with self.assertRaises(WorkflowError):
            parse_coder_status(
                "PROSAIC_CODER_STATUS: ready_for_review\n"
                "Additional text after marker\n"
            )


if __name__ == "__main__":
    unittest.main()
