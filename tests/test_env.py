from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from pointerflow.env import EnvFileError, load_env_file


class EnvFileTests(unittest.TestCase):
    def test_load_env_file_reads_key_values_without_shell_evaluation(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / "agent.env"
            env_path.write_text(
                "\n".join(
                    [
                        "# local provider config",
                        "POINTERFLOW_LLM_PROVIDER=ollama",
                        "POINTERFLOW_LLM_MODEL='qwen3.5'",
                        'OLLAMA_BASE_URL="http://127.0.0.1:11434"',
                    ]
                ),
                encoding="utf-8",
            )

            values = load_env_file(env_path)

        self.assertEqual(values["POINTERFLOW_LLM_PROVIDER"], "ollama")
        self.assertEqual(values["POINTERFLOW_LLM_MODEL"], "qwen3.5")
        self.assertEqual(values["OLLAMA_BASE_URL"], "http://127.0.0.1:11434")

    def test_load_env_file_rejects_malformed_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / "agent.env"
            env_path.write_text("POINTERFLOW_LLM_PROVIDER\n", encoding="utf-8")

            with self.assertRaises(EnvFileError):
                load_env_file(env_path)

    def test_load_env_file_rejects_invalid_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / "agent.env"
            env_path.write_text("1BAD=value\n", encoding="utf-8")

            with self.assertRaises(EnvFileError):
                load_env_file(env_path)


if __name__ == "__main__":
    unittest.main()
