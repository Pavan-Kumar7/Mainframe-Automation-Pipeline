import json
import tempfile
import unittest
from pathlib import Path

from pipeline.cli import PipelineError, extract_job_id, load_config, validate_jcl


class PipelineTests(unittest.TestCase):
    def test_load_valid_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"jcl_target": "USER.JCL(TEST)", "spool_dir": "spool"}), encoding="utf-8")
            self.assertEqual(load_config(path)["jcl_target"], "USER.JCL(TEST)")

    def test_reject_invalid_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"jcl_target": "not a dataset", "spool_dir": "spool"}), encoding="utf-8")
            with self.assertRaises(PipelineError):
                load_config(path)

    def test_validate_jcl(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "job.jcl"
            path.write_text("//JOB1 JOB (ACCT),'TEST'\\n//STEP1 EXEC PGM=IEFBR14\\n", encoding="utf-8")
            validate_jcl(path)

    def test_reject_empty_jcl(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.jcl"
            path.write_text("  ", encoding="utf-8")
            with self.assertRaises(PipelineError):
                validate_jcl(path)

    def test_extract_job_id(self):
        self.assertEqual(extract_job_id("Job submitted successfully. JOB12345"), "JOB12345")

    def test_missing_job_id(self):
        with self.assertRaises(PipelineError):
            extract_job_id("Submission completed")


if __name__ == "__main__":
    unittest.main()
