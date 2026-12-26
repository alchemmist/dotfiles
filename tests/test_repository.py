import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RepositoryTest(unittest.TestCase):
    def test_shared_workflow_matches(self):
        # Both tools load standalone workflow files from their own config root.
        workflow = 'workflows/pr-babysitter.py'
        self.assertEqual((ROOT / 'antex' / workflow).read_bytes(), (ROOT / 'codex' / workflow).read_bytes())

    def test_pi_mcp_does_not_depend_on_a_specific_home(self):
        servers = json.loads((ROOT / 'pi/mcp.json').read_text())['mcpServers']
        for server in servers.values():
            self.assertNotIn('/Users/', json.dumps(server))
            self.assertNotIn('/home/', json.dumps(server))
