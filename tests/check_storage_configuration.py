import re
from pathlib import Path
import unittest


ANSIBLE = Path(__file__).resolve().parents[1] / "ansible"


class StorageConfigurationTest(unittest.TestCase):
    def test_juicefs_mount_uses_the_region_used_when_formatting(self):
        storage = ANSIBLE / "roles" / "storage"
        format_tasks = (storage / "tasks" / "configure.yml").read_text()
        mount_unit = (storage / "templates" / "bdz-juicefs.service.j2").read_text()
        region = re.search(r'^    AWS_REGION: "?([^"\n]+)"?$', format_tasks, re.MULTILINE)
        self.assertIsNotNone(region)
        self.assertIn(f"Environment=AWS_REGION={region.group(1)}", mount_unit.splitlines())


if __name__ == "__main__":
    unittest.main()
