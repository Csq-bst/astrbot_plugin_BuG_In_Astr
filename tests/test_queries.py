import asyncio
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch


class Filters:
    PermissionType = types.SimpleNamespace(ADMIN="admin")

    def command(self, *args, **kwargs):
        return lambda fn: fn

    def command_group(self, *args, **kwargs):
        return lambda fn: self

    permission_type = command
    llm_tool = command


class Event:
    def __init__(self):
        self.sent = []

    def get_sender_id(self):
        return "123456"

    def plain_result(self, text):
        return text

    async def send(self, message):
        self.sent.append(message)


class GreedyStr(str):
    pass


def load_plugin():
    """Import the plugin with host services replaced by local test doubles."""
    modules = {}
    for name in (
        "astrbot",
        "astrbot.api",
        "astrbot.api.event",
        "astrbot.api.star",
        "astrbot.core",
        "astrbot.core.star",
        "astrbot.core.star.filter",
        "astrbot.core.star.filter.command",
        "astrbot.core.utils",
        "astrbot.core.utils.astrbot_path",
        "db_handler",
        "api_client",
    ):
        modules[name] = types.ModuleType(name)
    modules["astrbot.api.event"].filter = Filters()
    modules["astrbot.api.event"].AstrMessageEvent = Event
    modules["astrbot.api.star"].Context = object
    modules["astrbot.api.star"].Star = object
    modules["astrbot.api.star"].register = lambda *args: lambda cls: cls
    modules["astrbot.core.star.filter.command"].GreedyStr = GreedyStr
    modules["astrbot.core.utils.astrbot_path"].get_astrbot_data_path = lambda: "."
    modules["db_handler"].DatabaseManager = object
    for name in (
        "fetch_player_info",
        "fetch_guild_info",
        "fetch_leaderboard",
        "fetch_gamestats",
        "fetch_user_game_log",
        "fetch_match_details",
        "fetch_player_stats_2025",
    ):
        setattr(modules["api_client"], name, AsyncMock())
    path = Path(__file__).resolve().parents[1] / "main.py"
    spec = importlib.util.spec_from_file_location("bugidao_test_plugin", path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules), patch.object(sys, "path", sys.path.copy()):
        spec.loader.exec_module(module)
    return module


plugin = load_plugin()


class QueryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = object.__new__(plugin.MyPlugin)
        self.bot.config = {"auth_key": "test-key"}
        self.bot.db_manager = types.SimpleNamespace(
            get_game_id=AsyncMock(return_value="Steve")
        )
        self.event = Event()

    async def test_all_tools_send_data_before_returning_analysis_payload(self):
        data = {
            "kills": 0,
            "vip": False,
            "guild": None,
            "matches": [{"result": "胜利"}],
            "unknown": "保留",
        }
        cases = (
            ("tool_player", "fetch_player_info", (), ("Steve", "test-key")),
            ("tool_guild", "fetch_guild_info", (), ("Steve", "test-key")),
            ("tool_leaderboard", "fetch_leaderboard", (), ("Steve", "test-key")),
            (
                "tool_stats",
                "fetch_gamestats",
                ("bedwars",),
                ("", "Steve", "bedwars", "test-key"),
            ),
            ("tool_log", "fetch_user_game_log", (), ("Steve", "test-key", "1")),
            (
                "tool_match",
                "fetch_match_details",
                ("2025-01-01 12:00:00",),
                ("Steve", "test-key", "2025-01-01 12:00:00"),
            ),
            ("tool_2025", "fetch_player_stats_2025", (), ("Steve", "test-key")),
        )
        for method, api, args, expected in cases:
            with self.subTest(method=method):
                event = Event()
                completed = asyncio.Event()

                async def send(message):
                    event.sent.append(message)
                    await asyncio.sleep(0)
                    completed.set()

                event.send = send
                with patch.object(plugin, api, AsyncMock(return_value=data)) as fetch:
                    output = await getattr(self.bot, method)(event, *args)
                fetch.assert_awaited_once_with(*expected)
                self.assertTrue(completed.is_set())
                self.assertEqual(len(event.sent), 1)
                self.assertIn("kills：0", event.sent[0])
                self.assertIn("vip：否", event.sent[0])
                self.assertIn("guild：无", event.sent[0])
                self.assertIn("result：胜利", event.sent[0])
                self.assertIn("unknown：保留", event.sent[0])
                payload = json.loads(output.split("\n", 1)[1])
                self.assertEqual(payload["data"], data)
                self.assertEqual(payload["player"], "Steve")
                self.assertNotIn("test-key", output)
                self.assertIn("不要重复罗列数据", output)

    async def test_missing_binding_or_key_does_not_query_or_send_data(self):
        for bound, key in ((None, "test-key"), ("Steve", "")):
            with self.subTest(bound=bound, key=key):
                self.bot.db_manager.get_game_id.return_value = bound
                self.bot.config = {"auth_key": key}
                with patch.object(plugin, "fetch_player_info", AsyncMock()) as fetch:
                    result = await self.bot.tool_player(self.event)
                fetch.assert_not_awaited()
                self.assertEqual(self.event.sent, [])
                self.assertIn("未查询到数据", result)

    async def test_failed_api_does_not_claim_data_was_displayed(self):
        with patch.object(plugin, "fetch_player_info", AsyncMock(return_value=None)):
            result = await self.bot.tool_player(self.event)
        self.assertEqual(self.event.sent, [])
        self.assertIn("查询失败", result)
        self.assertNotIn("已单独展示", result)

    async def test_empty_results_are_not_treated_as_transport_failures(self):
        for data in ({}, []):
            with self.subTest(data=data):
                event = Event()
                with patch.object(
                    plugin, "fetch_player_info", AsyncMock(return_value=data)
                ):
                    result = await self.bot.tool_player(event)
                self.assertEqual(len(event.sent), 1)
                self.assertEqual(json.loads(result.split("\n", 1)[1])["data"], data)

    async def test_explicit_command_displays_data_without_analysis_payload(self):
        with patch.object(
            plugin, "fetch_player_info", AsyncMock(return_value={"kills": 3})
        ) as fetch:
            messages = [item async for item in self.bot.bjd_player(self.event)]
        fetch.assert_awaited_once_with("Steve", "test-key")
        self.assertEqual(len(messages), 1)
        self.assertIn("kills：3", messages[0])
        self.assertNotIn("分析点评", messages[0])
        self.assertEqual(self.event.sent, [])

    async def test_send_failure_does_not_report_success_to_model(self):
        self.event.send = AsyncMock(side_effect=RuntimeError("send failed"))
        with patch.object(
            plugin, "fetch_player_info", AsyncMock(return_value={"kills": 3})
        ) as fetch:
            with self.assertRaisesRegex(RuntimeError, "send failed"):
                await self.bot.tool_player(self.event)
        fetch.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
