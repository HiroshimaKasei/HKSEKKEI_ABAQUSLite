"""Check that the tools load and print how to connect an assistant on this PC. Changes nothing."""

import asyncio
import ctypes
import json
import locale
import sys
from pathlib import Path

import server

JAPANESE = "ja" in (locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "") if sys.platform == "win32" else "")
SERVER = Path(__file__).resolve().with_name("server.py")


def t(ja, en):
    return ja if JAPANESE else en


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    count = len(asyncio.run(server.mcp.list_tools()))
    config = {"mcpServers": {"abaqus-lite": {"command": sys.executable, "args": [str(SERVER)]}}}
    print(t(f"準備ができました：{count} 個のツール\n", f"Ready: {count} tools.\n"))
    print(t("Claude Code（このフォルダーで開く場合）：設定は不要です。初回に abaqus-lite の使用を許可してください。",
            "Claude Code, opened in this folder: nothing to set up. Allow the server abaqus-lite when it asks."))
    print(t("\nClaude Code（どのフォルダーでも使う場合）：次のコマンドを 1 回実行します。",
            "\nClaude Code, in any folder: run this once."))
    print(f'  claude mcp add --scope user abaqus-lite -- "{sys.executable}" "{SERVER}"')
    print(t("\nClaude Desktop：設定 > 開発者 > 構成を編集 で次の内容を追加し、Claude を再起動します。",
            "\nClaude Desktop: Settings > Developer > Edit Config, add this, then restart Claude."))
    print(json.dumps(config, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
