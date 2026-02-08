@echo off
chcp 65001 >nul
cd /d "C:\Code\realtimestt"
uv run python realtimestt.py -m auto
