#!/usr/bin/env python3
"""Generate README.md from README.template.md using live public data.

Zero external dependencies (Python 3.8+ standard library only).
Data sources:
- Open-Meteo (keyless): live weather & sunrise/sunset for Guangzhou, China.
- GitHub REST API (public repos only): recent updates & public repo count.
"""

from datetime import datetime, timedelta, timezone
import html
import json
import os
from pathlib import Path
import urllib.error
import urllib.request

OWNER = "AuroraKON6"
CITY_LAT = 23.1291
CITY_LON = 113.2644
CST = timezone(timedelta(hours=8))

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = ROOT / "README.template.md"
OUTPUT_PATH = ROOT / "README.md"

WMO_CODES = {
    0: ("晴", "Clear sky", "☀️"),
    1: ("大部晴朗", "Mainly clear", "🌤️"),
    2: ("多云", "Partly cloudy", "⛅"),
    3: ("阴", "Overcast", "☁️"),
    45: ("雾", "Fog", "🌫️"),
    48: ("冻雾", "Depositing rime fog", "🌫️"),
    51: ("毛毛雨", "Light drizzle", "🌦️"),
    53: ("小毛毛雨", "Moderate drizzle", "🌦️"),
    55: ("密集毛毛雨", "Dense drizzle", "🌧️"),
    56: ("冻毛毛雨", "Light freezing drizzle", "🌧️"),
    57: ("强冻毛毛雨", "Dense freezing drizzle", "🌧️"),
    61: ("小雨", "Slight rain", "🌦️"),
    63: ("中雨", "Moderate rain", "🌧️"),
    65: ("大雨", "Heavy rain", "🌧️"),
    66: ("冻雨", "Light freezing rain", "🌧️"),
    67: ("强冻雨", "Heavy freezing rain", "🌧️"),
    71: ("小雪", "Slight snow", "🌨️"),
    73: ("中雪", "Moderate snow", "🌨️"),
    75: ("大雪", "Heavy snow", "❄️"),
    77: ("米雪", "Snow grains", "🌨️"),
    80: ("阵雨", "Slight rain showers", "🌦️"),
    81: ("中阵雨", "Moderate rain showers", "🌧️"),
    82: ("强阵雨", "Violent rain showers", "⛈️"),
    85: ("阵雪", "Slight snow showers", "🌨️"),
    86: ("强阵雪", "Heavy snow showers", "❄️"),
    95: ("雷阵雨", "Thunderstorm", "⛈️"),
    96: ("雷暴伴小冰雹", "Thunderstorm with slight hail", "⛈️"),
    99: ("雷暴伴强冰雹", "Thunderstorm with heavy hail", "⛈️"),
}


def fetch_json(url, headers=None, timeout=15):
    req_headers = {"User-Agent": f"{OWNER}-profile-readme-updater"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_weather_block():
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={CITY_LAT}&longitude={CITY_LON}"
        "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day"
        "&daily=sunrise,sunset"
        "&timezone=Asia%2FShanghai&forecast_days=1"
    )
    try:
        data = fetch_json(url)
        current = data["current"]
        daily = data["daily"]
        temp = round(float(current["temperature_2m"]), 1)
        apparent = round(float(current["apparent_temperature"]), 1)
        humidity = int(round(float(current["relative_humidity_2m"])))
        wind = round(float(current["wind_speed_10m"]), 1)
        code = int(current["weather_code"])
        is_day = int(current.get("is_day", 1))
        zh, en, emoji = WMO_CODES.get(code, ("多云", "Cloudy", "⛅"))
        if is_day == 0 and code in (0, 1):
            emoji = "🌙"
            zh = "晴朗夜晚" if code == 0 else "大部晴朗"
            en = "Clear night" if code == 0 else "Mainly clear night"
        elif is_day == 0 and code == 2:
            emoji = "☁️"
        sunrise = daily["sunrise"][0].split("T")[1][:5]
        sunset = daily["sunset"][0].split("T")[1][:5]
        return (
            f"Currently, the weather is: <b>{temp}°C</b> (feels like <b>{apparent}°C</b>), "
            f"<i>{zh} / {en}</i> {emoji}<br/>\n"
            f"Humidity 湿度: <b>{humidity}%</b> · Wind 风速: <b>{wind} km/h</b><br/>\n"
            f"Today, the sun rises at <b>{sunrise}</b> and sets at <b>{sunset}</b> (CST / UTC+8)."
        )
    except Exception as exc:
        print(f"[warn] weather fetch failed: {exc}")
        return (
            "Live weather temporarily unavailable · 实时天气暂未拉取成功，"
            "将在下次定时任务自动重试 (CST / UTC+8)."
        )


def build_recent_updates():
    url = f"https://api.github.com/users/{OWNER}/repos?type=owner&sort=pushed&per_page=100"
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        repos = fetch_json(url, headers=headers)
        # Strictly include public repositories only.
        all_public = [
            r
            for r in repos
            if r.get("private") is False
            and r.get("visibility", "public") == "public"
        ]
        # Count matches the profile tab (non-profile public repos once created -> exclude profile repo or match profile tab).
        repo_count = len(all_public)

        candidates = [
            r
            for r in all_public
            if r.get("fork") is False
            and r.get("name", "").lower() != OWNER.lower()
            and (r.get("description") or "").strip()
        ]
        candidates.sort(key=lambda r: r.get("pushed_at") or r.get("updated_at") or "", reverse=True)

        items = []
        for repo in candidates[:5]:
            name = html.escape(repo["name"])
            html_url = html.escape(repo["html_url"])
            desc = html.escape((repo.get("description") or "").strip())
            if len(desc) > 120:
                desc = desc[:117] + "..."
            lang = repo.get("language")
            lang_badge = f" <code>{html.escape(lang)}</code>" if lang else ""
            raw_date = (repo.get("pushed_at") or repo.get("updated_at") or "")[:10]
            date_str = html.escape(raw_date)
            items.append(
                f'  <li><a href="{html_url}"><b>{name}</b></a>{lang_badge} · <sub>{date_str}</sub>'
                f"<br/><i>{desc}</i></li>"
            )

        if not items:
            items = ['  <li>暂无近期公开仓库更新 · No recent public updates yet.</li>']

        return "\n".join(items), str(repo_count)
    except Exception as exc:
        print(f"[warn] github repos fetch failed: {exc}")
        return (
            '  <li><a href="https://github.com/AuroraKON6?tab=repositories">'
            "<b>View all public repositories · 查看全部公开仓库</b></a></li>",
            "20",
        )


def main():
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    now_cst = datetime.now(CST)
    refresh_date = now_cst.strftime("%Y-%m-%d %H:%M CST")

    weather_block = build_weather_block()
    recent_updates, repo_count = build_recent_updates()

    rendered = (
        template.replace("{{WEATHER_BLOCK}}", weather_block)
        .replace("{{RECENT_UPDATES}}", recent_updates)
        .replace("{{REFRESH_DATE}}", refresh_date)
        .replace("{{PUBLIC_REPO_COUNT}}", repo_count)
    )

    OUTPUT_PATH.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"[ok] wrote {OUTPUT_PATH} ({len(rendered)} chars, public_repos={repo_count}, time={refresh_date})")


if __name__ == "__main__":
    main()
