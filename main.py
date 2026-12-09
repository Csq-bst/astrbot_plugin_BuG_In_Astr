from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.core.star.filter.command import GreedyStr
import json
import sys
from pathlib import Path
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from db_handler import DatabaseManager
from api_client import (
    fetch_leaderboard,
    fetch_gamestats,
    fetch_player_info,
    fetch_guild_info,
    fetch_match_details,
    fetch_player_stats_2025,
    fetch_user_game_log,
)
from astrbot.core.utils.astrbot_path import get_astrbot_data_path


@register(
    "布吉岛查询",
    "醋酸铅糖不是糖",
    'BuG-In-Astr允许你通过Astrbot访问你在Minecraft服务器"布吉岛"中的数据',
    "1.0.0",
)
class MyPlugin(Star):
    def __init__(self, context: Context, config: Dict):
        super().__init__(context)
        self.config = config

        data_path = Path(get_astrbot_data_path())
        db_path = data_path / "plugin_data" / self.name / "player_data.db"
        self.db_manager = DatabaseManager(db_path)

    async def initialize(self):
        """初始化数据库"""
        await self.db_manager.init_db()

    # ========== 绑定/解绑 ==========

    @filter.command("register", alias={"绑定"})
    async def register_player(self, event: AstrMessageEvent, game_id: str):
        """绑定 QQ 账号到游戏 ID"""
        qq_id = event.get_sender_id()
        result = await self.db_manager.bind_player(qq_id, game_id)
        if result:
            yield event.plain_result("绑定成功！")
        else:
            yield event.plain_result("绑定失败！")

    @filter.command("unbind", alias={"解绑"})
    async def unbind_player(self, event: AstrMessageEvent):
        """解除绑定"""
        qq_id = event.get_sender_id()
        result = await self.db_manager.unbind_player(qq_id)
        if result:
            yield event.plain_result("解绑成功！")
        else:
            yield event.plain_result("解绑失败！")

    @filter.permission_type(filter.PermissionType.ADMIN)
    @filter.command("update_auth_key")
    async def update_auth_key(self, event: AstrMessageEvent, new_key: str):
        """管理员更新 API 鉴权 Key"""
        self.config["auth_key"] = new_key
        self.config.save_config()
        yield event.plain_result("API 鉴权 Key 已更新！")

    # ========== 查询指令组 ==========

    @filter.command_group("bjd")
    def bjd(self):
        """布吉岛数据查询指令组"""
        pass

    @bjd.command("player")
    async def bjd_player(self, event: AstrMessageEvent):
        """查询玩家基本信息"""
        qq_id = event.get_sender_id()
        game_id = await self.db_manager.get_game_id(qq_id)
        if not game_id:
            yield event.plain_result("请先使用 /register 绑定游戏ID")
            return

        auth_key = self.config["auth_key"]
        data = await fetch_player_info(game_id, auth_key)
        if data is not None:
            yield event.plain_result(
                f"📊 {game_id} 的玩家信息：\n{self._format_data(data)}"
            )
        else:
            yield event.plain_result("查询失败，请检查游戏ID或API密钥。")

    @bjd.command("guild")
    async def bjd_guild(self, event: AstrMessageEvent):
        """查询公会信息"""
        qq_id = event.get_sender_id()
        game_id = await self.db_manager.get_game_id(qq_id)
        if not game_id:
            yield event.plain_result("请先使用 /register 绑定游戏ID")
            return

        auth_key = self.config["auth_key"]
        data = await fetch_guild_info(game_id, auth_key)
        if data is not None:
            yield event.plain_result(
                f"🏰 {game_id} 的公会信息：\n{self._format_data(data)}"
            )
        else:
            yield event.plain_result("查询失败，请检查游戏ID或API密钥。")

    @bjd.command("leaderboard")
    async def bjd_leaderboard(self, event: AstrMessageEvent):
        """查询排行榜"""
        qq_id = event.get_sender_id()
        game_id = await self.db_manager.get_game_id(qq_id)
        if not game_id:
            yield event.plain_result("请先使用 /register 绑定游戏ID")
            return

        auth_key = self.config["auth_key"]
        data = await fetch_leaderboard(game_id, auth_key)
        if data is not None:
            yield event.plain_result(
                f"🏆 {game_id} 的排行榜数据：\n{self._format_data(data)}"
            )
        else:
            yield event.plain_result("查询失败，请检查游戏ID或API密钥。")

    @bjd.command("stats")
    async def bjd_stats(self, event: AstrMessageEvent, gametype: str):
        """查询游戏统计数据，需指定游戏类型（如 bedwars）"""
        qq_id = event.get_sender_id()
        game_id = await self.db_manager.get_game_id(qq_id)
        if not game_id:
            yield event.plain_result("请先使用 /register 绑定游戏ID")
            return

        auth_key = self.config["auth_key"]
        data = await fetch_gamestats("", game_id, gametype, auth_key)
        if data is not None:
            yield event.plain_result(
                f"🎮 {game_id} 的 {gametype} 数据：\n{self._format_data(data)}"
            )
        else:
            yield event.plain_result("查询失败，请检查游戏ID或API密钥。")

    @bjd.command("log")
    async def bjd_log(self, event: AstrMessageEvent, page: str = "1"):
        """查询对局记录，可选页码参数"""
        qq_id = event.get_sender_id()
        game_id = await self.db_manager.get_game_id(qq_id)
        if not game_id:
            yield event.plain_result("请先使用 /register 绑定游戏ID")
            return

        auth_key = self.config["auth_key"]
        data = await fetch_user_game_log(game_id, auth_key, page)
        if data is not None:
            yield event.plain_result(
                f"📜 {game_id} 的对局记录（第{page}页）：\n{self._format_data(data)}"
            )
        else:
            yield event.plain_result("查询失败，请检查游戏ID或API密钥。")

    @bjd.command("match")
    async def bjd_match(self, event: AstrMessageEvent, date: GreedyStr):
        """查询比赛详情，需指定日期（如 2025-01-01）"""
        qq_id = event.get_sender_id()
        game_id = await self.db_manager.get_game_id(qq_id)
        if not game_id:
            yield event.plain_result("请先使用 /register 绑定游戏ID")
            return

        auth_key = self.config["auth_key"]
        data = await fetch_match_details(game_id, auth_key, date)
        if data is not None:
            yield event.plain_result(
                f"⚔️ {game_id} 在 {date} 的比赛详情：\n{self._format_data(data)}"
            )
        else:
            yield event.plain_result("查询失败，请检查游戏ID、日期或API密钥。")

    @bjd.command("2025")
    async def bjd_2025(self, event: AstrMessageEvent):
        """查询 2025 年度总结"""
        qq_id = event.get_sender_id()
        game_id = await self.db_manager.get_game_id(qq_id)
        if not game_id:
            yield event.plain_result("请先使用 /register 绑定游戏ID")
            return

        auth_key = self.config["auth_key"]
        data = await fetch_player_stats_2025(game_id, auth_key)
        if data is not None:
            yield event.plain_result(
                f"🎉 {game_id} 的 2025 年度总结：\n{self._format_data(data)}"
            )
        else:
            yield event.plain_result("查询失败，请检查游戏ID或API密钥。")

    @filter.permission_type(filter.PermissionType.ADMIN)
    @bjd.command("list")
    async def bjd_list(self, event: AstrMessageEvent):
        """管理员查看所有绑定记录"""
        rows = await self.db_manager.get_all_bindings()
        if not rows:
            yield event.plain_result("暂无绑定记录。")
            return

        lines = [f"📋 当前共有 {len(rows)} 条绑定记录："]
        for qq_id, game_id, created_at in rows:
            lines.append(f"QQ: {qq_id} → {game_id} ({created_at})")
        yield event.plain_result("\n".join(lines))

    # ========== LLM 工具 ==========

    @filter.llm_tool(name="bjd_player")
    async def tool_player(self, event: AstrMessageEvent) -> str:
        """查询已绑定的布吉岛玩家的基础信息，如等阶、公会、VIP等级等。"""
        return await self._run_query(event, fetch_player_info, "玩家信息")

    @filter.llm_tool(name="bjd_guild")
    async def tool_guild(self, event: AstrMessageEvent) -> str:
        """查询已绑定的布吉岛玩家的公会信息。"""
        return await self._run_query(event, fetch_guild_info, "公会信息")

    @filter.llm_tool(name="bjd_leaderboard")
    async def tool_leaderboard(self, event: AstrMessageEvent) -> str:
        """查询已绑定的布吉岛玩家的排行榜数据。"""
        return await self._run_query(event, fetch_leaderboard, "排行榜")

    @filter.llm_tool(name="bjd_stats")
    async def tool_stats(self, event: AstrMessageEvent, gametype: str) -> str:
        """查询已绑定的布吉岛玩家的游戏统计数据。

        先展示格式化数据，再基于返回数据简短分析点评，避免重复罗列数据。

        Args:
            gametype(string): 游戏类型，如 bedwars, skywars, vdefense, arenapvp, anqu, kitbattle, anni, achievement
        """
        return await self._run_query(
            event,
            lambda g, k: fetch_gamestats("", g, gametype, k),
            f"{gametype} 游戏统计",
        )

    @filter.llm_tool(name="bjd_log")
    async def tool_log(self, event: AstrMessageEvent, page: str = "1") -> str:
        """查询已绑定的布吉岛玩家的对局记录。

        先展示格式化数据，再基于返回数据简短分析点评，避免重复罗列数据。

        Args:
            page(string): 页码，默认为1
        """
        return await self._run_query(
            event,
            lambda g, k: fetch_user_game_log(g, k, page),
            f"对局记录（第 {page} 页）",
        )

    @filter.llm_tool(name="bjd_match")
    async def tool_match(self, event: AstrMessageEvent, date: str) -> str:
        """查询已绑定的布吉岛玩家的某场比赛详情。

        先展示格式化数据，再基于返回数据简短分析点评，避免重复罗列数据。

        Args:
            date(string): 日期，格式 yyyy-MM-dd HH:mm:ss
        """
        return await self._run_query(
            event, lambda g, k: fetch_match_details(g, k, date), f"比赛详情（{date}）"
        )

    @filter.llm_tool(name="bjd_2025")
    async def tool_2025(self, event: AstrMessageEvent) -> str:
        """查询已绑定的布吉岛玩家的2025年度总结数据。"""
        return await self._run_query(event, fetch_player_stats_2025, "2025 年度总结")

    # ========== 内部辅助 ==========

    @staticmethod
    def _format_data(data, level: int = 0) -> str:
        """Render JSON values as indented fields without discarding unknown keys.

        Args:
            data: The JSON value returned by the API.
            level: The current indentation depth.

        Returns:
            Human-readable fields, including nested objects and lists.
        """
        pad = "  " * level
        if isinstance(data, dict):
            if not data:
                return pad + "（无数据）"
            lines = []
            for key, value in data.items():
                if isinstance(value, (dict, list)):
                    lines.append(
                        f"{pad}{key}：\n{MyPlugin._format_data(value, level + 1)}"
                    )
                else:
                    lines.append(f"{pad}{key}：{MyPlugin._format_data(value)}")
            return "\n".join(lines)
        if isinstance(data, list):
            if not data:
                return pad + "（无记录）"
            return "\n".join(
                f"{pad}[{index}]\n{MyPlugin._format_data(value, level + 1)}"
                for index, value in enumerate(data, start=1)
            )
        if data is None:
            return pad + "无"
        if isinstance(data, bool):
            return pad + ("是" if data else "否")
        return pad + str(data)

    async def _run_query(self, event: AstrMessageEvent, query_func, title: str) -> str:
        """Send formatted data once and return the same data for model analysis.

        Args:
            event: The event that triggered the tool call.
            query_func: An asynchronous query accepting the game ID and API key.
            title: The query label, including any mode, page, or match time.

        Returns:
            Raw JSON with analysis guidance, or a query failure explanation.
        """
        game_id = await self.db_manager.get_game_id(event.get_sender_id())
        if not game_id:
            return "未查询到数据，请先使用 /register 绑定游戏ID；不要编造统计或评价。"
        auth_key = self.config.get("auth_key", "")
        if not auth_key:
            return "未查询到数据，请先配置 API 密钥；不要编造统计或评价。"
        data = await query_func(game_id, auth_key)
        if data is None:
            return "查询失败，请检查游戏ID、查询参数或API密钥；没有数据可供分析。"

        message = f"📊 {game_id} · {title}\n{self._format_data(data)}"
        await event.send(event.plain_result(message))
        payload = json.dumps(
            {"query": title, "player": game_id, "data": data}, ensure_ascii=False
        )
        return (
            "格式化查询结果已单独展示给用户。请以当前角色的语气简短分析点评，"
            "不要重复罗列数据；只依据以下数据，不要编造排名、胜率、历史变化或因果。"
            "如果接口返回错误或数据不足，请如实说明，不要强行评价。\n" + payload
        )

    @filter.command("bjdhelp")
    async def help(self, event: AstrMessageEvent):
        """显示帮助信息"""
        msg = (
            "📖 布吉岛查询插件使用说明\n\n"
            "/register <游戏ID> 或 /绑定 <游戏ID>  - 绑定QQ到游戏ID\n"
            "/unbind 或 /解绑  - 解除绑定\n"
            "/update_auth_key <key>  - 管理员更新API密钥\n\n"
            "/bjd player  - 查询玩家信息\n"
            "/bjd guild  - 查询公会信息\n"
            "/bjd leaderboard  - 查询排行榜\n"
            "/bjd stats <游戏类型>  - 查询游戏数据（bedwars, skywars 等）\n"
            "/bjd log [页码]  - 查询对局记录\n"
            "/bjd match <日期>  - 查询比赛详情（yyyy-MM-dd HH:mm:ss）\n"
            "/bjd 2025  - 查询2025年度总结\n"
            "/bjd list  - 显示所有绑定记录(按时间倒序)\n"
            "/bjdhelp  - 显示本帮助"
        )
        yield event.plain_result(msg)

    async def terminate(self):
        """插件被卸载/停用时调用"""
        pass
