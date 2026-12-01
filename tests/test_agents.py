"""The agents are wired correctly: every MCP tool an agent may call exists on the server
(per the recorded tools/list), server names match .mcp.json, and every skill names an agent."""
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS = os.path.join(ROOT, ".claude", "agents")
SKILLS = os.path.join(ROOT, ".claude", "skills")
SERVER_FIXTURE = {"nse-bhavcopy": "tools_bhavcopy.json", "cm-market": "tools_live.json"}
BUILTIN = {"Bash", "Read", "Grep", "Glob", "Write", "Edit", "WebFetch", "WebSearch"}


def frontmatter(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    assert m, "%s has no frontmatter" % path
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return meta, m.group(2)


def server_tools():
    out = {}
    for server, f in SERVER_FIXTURE.items():
        with open(os.path.join(ROOT, "tests", "fixtures", f), encoding="utf-8") as fh:
            out[server] = {t["name"] for t in json.load(fh)}
    return out


class AgentWiringTests(unittest.TestCase):
    def setUp(self):
        self.agents = {f[:-3]: frontmatter(os.path.join(AGENTS, f)) for f in sorted(os.listdir(AGENTS)) if f.endswith(".md")}
        self.tools = server_tools()

    def test_mcp_json_matches(self):
        with open(os.path.join(ROOT, ".mcp.json"), encoding="utf-8") as fh:
            servers = json.load(fh)["mcpServers"]
        self.assertEqual(set(servers), set(SERVER_FIXTURE))
        for s in servers.values():
            self.assertEqual(s["type"], "http")
            self.assertTrue(s["url"].startswith("https://mcp.nseindia.in/"))

    def test_agents_have_required_fields_and_are_documented(self):
        self.assertGreaterEqual(len(self.agents), 6)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            readme = fh.read()
        for name, (meta, body) in self.agents.items():
            self.assertEqual(meta.get("name"), name)
            self.assertGreater(len(meta.get("description", "")), 60, name)
            self.assertIn(meta.get("model"), ("sonnet", "haiku", "opus", "inherit"), name)
            self.assertIn("## Output", body, name)
            self.assertIn("## Rules", body, name)
            self.assertRegex(body, r"(?i)not investment advice|no recommendations|never give buy", name)
            self.assertIn("(.claude/agents/%s.md)" % name, readme, "%s is missing from the README table" % name)

    def test_every_listed_tool_exists(self):
        for name, (meta, body) in self.agents.items():
            for tool in [t.strip() for t in meta["tools"].split(",") if t.strip()]:
                if tool in BUILTIN:
                    continue
                m = re.match(r"^mcp__([a-z-]+)__([A-Za-z0-9_]+)$", tool)
                self.assertTrue(m, "%s: bad tool name %s" % (name, tool))
                self.assertIn(m.group(2), self.tools[m.group(1)], "%s: %s not on %s" % (name, m.group(2), m.group(1)))

    def test_tools_mentioned_in_prompt_are_allowed(self):
        all_tools = set().union(*self.tools.values())
        for name, (meta, body) in self.agents.items():
            allowed = {t.strip().split("__")[-1] for t in meta["tools"].split(",")}
            for word in set(re.findall(r"`([a-z_0-9]+)`", body)):
                if word in all_tools:
                    self.assertIn(word, allowed, "%s mentions %s but may not call it" % (name, word))

    def test_skills_point_at_agents(self):
        for d in sorted(os.listdir(SKILLS)):
            meta, body = frontmatter(os.path.join(SKILLS, d, "SKILL.md"))
            self.assertEqual(meta.get("name"), d)
            m = re.search(r"\*\*([a-z-]+)\*\* subagent", body)
            self.assertTrue(m and m.group(1) in self.agents, "skill %s names no known agent" % d)
            self.assertIn("$ARGUMENTS", body)


if __name__ == "__main__":
    unittest.main()
