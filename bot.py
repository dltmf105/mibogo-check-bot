import os
import time as clock
from telegram.error import NetworkError, BadRequest
import re
import json
import asyncio
import logging
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from telegram import Update
from telegram.ext import ChatMemberHandler, ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
TOKEN = os.getenv("BOT_TOKEN", "").strip()
def resolve_service_url():
    # Render가 자동으로 제공하는 서비스 주소 우선, 외부 환경에서는 기존 설정 사용
    url = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if url:
        return url
    if hostname:
        return "https://" + hostname
    return os.getenv("WEBHOOK_URL", "").strip().rstrip("/")


WEBHOOK_URL = resolve_service_url()
PORT = int(os.getenv("PORT", "10000"))
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()
KST = ZoneInfo("Asia/Seoul")

# Render 환경변수. 설정 전에는 보고를 저장하거나 공유하지 않습니다.
OWNER = os.getenv("REPORT_OWNER_ID", "").strip()
TARGET = os.getenv("REPORT_CHAT_ID", "").strip()


def is_allowed(update):
    user = update.effective_user
    return bool(update.message and user and update.effective_chat.type == "private"
                and str(user.id) == OWNER and not user.is_bot)


async def joined(update: Update, context: ContextTypes.DEFAULT_TYPE):
    event = update.my_chat_member
    if (not OWNER.isdecimal() or event.chat.type not in ("group", "supergroup")
            or event.new_chat_member.status not in ("member", "administrator")
            or event.old_chat_member.status in ("member", "administrator")):
        return
    await context.bot.send_message(chat_id=int(OWNER), text=(
        f"봇이 추가된 방: {event.chat.title}\nREPORT_CHAT_ID 설정값: {event.chat.id}\n"
        "취합방이 맞는지 확인하고 Render에 등록하세요. 자동 변경되지 않습니다."))


async def target_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    if not re.fullmatch(r"-[1-9][0-9]*", TARGET):
        await update.message.reply_text("REPORT_CHAT_ID를 설정하세요.")
        return
    chat = await context.bot.get_chat(int(TARGET))
    await update.message.reply_text(f"결과 전송 방: {chat.title} ({chat.id})")


# 전체 명단: 이름 뒤 숫자도 정확히 검사합니다.
MEMBERS = {
    "창조/1/최아선",
    "창조/1/김세연",
    "창조/1/나다은",
    "창조/1/강수빈",
    "창조/1/곽혜미",
    "창조/1/곽혜진",
    "창조/1/김성주",
    "창조/1/김아린",
    "창조/1/김연지",
    "창조/1/김은혜1",
    "창조/1/박민혁",
    "창조/1/반진후",
    "창조/1/송예주",
    "창조/1/이덕희",
    "창조/1/이상민",
    "창조/1/이소평",
    "창조/1/이은혜",
    "창조/1/이혜연",
    "창조/1/임장혁",
    "창조/1/정우혁",
    "창조/1/정현1",
    "창조/1/최미나",
    "창조/1/최세란",
    "창조/1/한헌영",
    "창조/1/황소윤",
    "창조/1/김영재",
    "창조/2/남완전",
    "창조/2/김이슬",
    "창조/2/박효범",
    "창조/2/오민석",
    "창조/2/김명재",
    "창조/2/김미정",
    "창조/2/김연우",
    "창조/2/김유찬",
    "창조/2/김채윤",
    "창조/2/김희원",
    "창조/2/나연균",
    "창조/2/노제나",
    "창조/2/명윤성",
    "창조/2/문철균",
    "창조/2/박세진",
    "창조/2/서시온",
    "창조/2/윤소영",
    "창조/2/윤주혜",
    "창조/2/이람희",
    "창조/2/이유진3",
    "창조/2/이지영",
    "창조/2/전영훈",
    "창조/2/정유빈",
    "창조/2/정은진",
    "창조/2/정주호",
    "창조/2/조찬익",
    "창조/2/최건우",
    "창조/2/한슬비",
    "창조/3/김수연3",
    "창조/3/기형진",
    "창조/3/김애림",
    "창조/3/정수철",
    "창조/3/김다원2",
    "창조/3/김민영",
    "창조/3/김은비2",
    "창조/3/김의령",
    "창조/3/김지호",
    "창조/3/김희주",
    "창조/3/나찬민",
    "창조/3/서상국",
    "창조/3/심재원",
    "창조/3/유정현",
    "창조/3/이인영",
    "창조/3/임혜정",
    "창조/3/장민혁",
    "창조/3/장희원",
    "창조/3/정가은",
    "창조/3/조서희",
    "창조/3/조원진",
    "창조/3/최지나",
    "창조/3/하세린",
    "창조/3/한수연2",
    "창조/3/지정우",
    "창조/4/허유림",
    "창조/4/박재연",
    "창조/4/배은빈",
    "창조/4/국혜진",
    "창조/4/김도연1",
    "창조/4/김민지2",
    "창조/4/김서진",
    "창조/4/김수현1",
    "창조/4/김순민",
    "창조/4/김연지2",
    "창조/4/박다혜",
    "창조/4/박시은1",
    "창조/4/서예린",
    "창조/4/양은우",
    "창조/4/유지은",
    "창조/4/윤나름",
    "창조/4/이상철",
    "창조/4/정수",
    "창조/4/정애리",
    "창조/4/정현주2",
    "창조/4/정효섭",
    "창조/4/최수호",
    "창조/4/최인영",
    "창조/4/황민수",
    "창조/4/이지수",
    "창조/5/김수화",
    "창조/5/문소원",
    "창조/5/김세령",
    "창조/5/김유권",
    "창조/5/김주연",
    "창조/5/김하늘",
    "창조/5/김형준1",
    "창조/5/박유찬",
    "창조/5/박평화",
    "창조/5/신정민",
    "창조/5/우서영",
    "창조/5/이정인",
    "창조/5/이주미",
    "창조/5/장아원",
    "창조/5/장은혜",
    "창조/5/장혜진",
    "창조/5/전덕성",
    "창조/5/주혜진",
    "창조/5/유은섭",
    "창조/6/최보선",
    "창조/6/손주연",
    "창조/6/이규일",
    "창조/6/강경호",
    "창조/6/고영건",
    "창조/6/김다운",
    "창조/6/김예림",
    "창조/6/김은설",
    "창조/6/김주영",
    "창조/6/김창민",
    "창조/6/김호성",
    "창조/6/서은수",
    "창조/6/윤상준",
    "창조/6/이명아",
    "창조/6/이해성",
    "창조/6/정한서",
    "창조/6/조은서1",
    "창조/6/조의연",
    "창조/6/한대준",
    "창조/6/황도진",
    "창조/6/임홍열",
    "창조/6/문성준",
}

# 엄격한 보고 양식 검사: 한 줄에 한 사람
ORAL_STATUSES = {"연락두절", "친분만남", "말씀전달"}


def report_times(cycle_id):
    if cycle_id.startswith("WED_THU_"):
        return ("12시", "19시반", "21시반")
    if cycle_id.startswith("SUN_MON_"):
        return ("8시", "12시", "15시", "19시반")
    raise ValueError("알 수 없는 보고 회차입니다.")


def guess_report_label(parts, raw):
    # 오류 안내용 식별이며 이 결과로 보고 완료 처리하지 않습니다.
    for i, value in enumerate(parts):
        if value.strip() == "창조" and i + 2 < len(parts):
            return "/".join(p.strip() for p in parts[i:i + 3])
    known_names = {m.split("/")[2] for m in MEMBERS}
    matches = [p.strip() for p in parts if p.strip() in known_names]
    if len(set(matches)) == 1:
        return matches[0]
    tokens = set(re.findall(r"[가-힣A-Za-z0-9_-]+", raw))
    names = tokens & known_names
    if len(names) == 1:
        return next(iter(names))
    # 소속이 틀린 경우에도 예상 이름 칸으로 안내
    if len(parts) == 7:
        return "/".join(p.strip() for p in parts[1:4])
    if len(parts) == 5:
        return "/".join(p.strip() for p in parts[:3])
    return "이름 확인 불가"


def validate_report_line(raw, cycle_id):
    line = raw.strip()  # 붙여넣기로 생긴 줄 앞뒤 공백만 허용
    parts = line.split("/")
    label = guess_report_label(parts, line)
    errors = []
    if any(p != p.strip() for p in parts):
        errors.append("/ 앞뒤 공백을 지워 주세요.")
    expected_count = 5 if "구두전달" in line or len(parts) == 5 else 7
    if len(parts) == expected_count:
        missing_indices = [i for i, part in enumerate(parts) if not part.strip()]
        if missing_indices:
            video = len(parts) == 7
            for index in missing_indices:
                if index == (1 if video else 0):
                    errors.append("창조를 입력해 주세요.")
                elif video and index == 5:
                    errors.append("영상을 입력해 주세요.")
                elif not video and index == 3:
                    errors.append("구두전달을 입력해 주세요.")
                elif index == (2 if video else 1):
                    name = parts[3 if video else 2].strip()
                    teams = {m.split("/")[1] for m in MEMBERS if m.split("/")[2] == name}
                    if len(teams) == 1:
                        errors.append(f"구역에 {next(iter(teams))}을 입력해 주세요.")
                    else:
                        errors.append("명단에 등록된 구역 번호를 입력해 주세요.")
                elif index == (3 if video else 2):
                    errors.append("명단에 등록된 이름을 넘버링까지 입력해 주세요.")
                elif video and index == 0:
                    if parts[4].strip() in {"대체", "기도", "내복"}:
                        errors.append("그외를 입력해 주세요.")
                    else:
                        errors.append("보고 시간을 입력해 주세요: " + "·".join(report_times(cycle_id)) + "·그외")
                elif video and index == 4:
                    if parts[0].strip() in report_times(cycle_id):
                        errors.append("정시를 입력해 주세요.")
                    elif parts[0].strip() == "그외" and parts[6].strip() in {"줌", "인시센"}:
                        errors.append("대체를 입력해 주세요.")
                    else:
                        errors.append("대체·기도·내복 중 해당하는 내용을 입력해 주세요.")
                elif video and index == 6:
                    if parts[0].strip() in report_times(cycle_id) or parts[4].strip() in {"기도", "내복"}:
                        errors.append("대면을 입력해 주세요.")
                    else:
                        errors.append("줌, 대면 또는 인시센을 입력해 주세요.")
                else:
                    errors.append("연락두절·친분만남·말씀전달 중 해당하는 내용을 입력해 주세요.")
            return None, label, list(dict.fromkeys(errors))
    elif any(part == "" for part in parts):
        errors.append("/가 불필요하게 들어가 있습니다. // 또는 맨 앞·맨 끝의 /를 확인해 주세요.")
    # 빠진 / 위치를 알 수 있으면 위치까지 알려 줍니다.
    # 잘못 쓴 문구를 자동 수정해서 완료 처리하지는 않습니다.
    if "구두전달" in line and len(parts) != 5:
        if re.search(r"구두전달(?:연락두절|친분만남|말씀전달)", line):
            errors.append("구두전달 뒤에 /가 없습니다. 예: 구두전달/말씀전달")
        elif re.search(r"[^/]구두전달", line):
            errors.append("구두전달 앞에 /가 없습니다. 이름/구두전달로 적어 주세요.")
        elif len(parts) < 5:
            errors.append("/가 없거나 보고 내용이 빠져 있습니다. 창조/구역/이름/구두전달/상태로 적어 주세요.")
        elif not any(part == "" for part in parts):
            errors.append("구두전달 보고에 불필요한 항목이나 /가 있습니다. 창조/구역/이름/구두전달/상태로 적어 주세요.")
        return None, label, list(dict.fromkeys(errors))

    if len(parts) not in (5, 7):
        missing_time_slash = re.match(r"(8시|12시|15시|19시반|21시반|그외)창조/", line)
        if missing_time_slash:
            errors.append(f"{missing_time_slash.group(1)} 뒤에 /가 없습니다.")
        elif len(parts) == 6 and parts[0] == "창조":
            errors.append("보고 시간이 없습니다. 시간/창조/구역/이름/구분/영상/방식으로 적어 주세요.")
        elif re.search(r"영상(?:줌|대면|인시센)", line):
            errors.append("영상 뒤에 /가 없습니다. 영상/줌, 영상/대면 또는 영상/인시센으로 적어 주세요.")
        elif re.search(r"(?:정시|대체|기도|내복)영상", line):
            errors.append("보고 구분 뒤에 /가 없습니다. 정시/영상·대체/영상·기도/영상·내복/영상으로 적어 주세요.")
        elif len(parts) < 7 and not any(part == "" for part in parts):
            errors.append("/가 없거나 보고 내용이 빠져 있습니다. 시간/창조/구역/이름/구분/영상/방식으로 적어 주세요.")
        elif not any(part == "" for part in parts):
            errors.append("불필요한 항목이나 /를 지워 주세요. 시간/창조/구역/이름/구분/영상/방식으로 적어 주세요.")
        return None, label, list(dict.fromkeys(errors))

    is_video = len(parts) == 7
    if is_video:
        time, org, team, name, kind, media, method = parts
    else:
        org, team, name, kind, status = parts

    if org != "창조":
        errors.append(f"{org or '빈칸'}이 아닌 창조로 하세요.")
    if team not in {"1", "2", "3", "4", "5", "6"}:
        errors.append(f"구역은 1~6 중 명단에 있는 번호여야 합니다. 입력: {team!r}")
    member = f"{org}/{team}/{name}"
    # 창조 오타는 위에서 안내하므로 명단 검사는 구역·이름만 별도로 확인
    if f"창조/{team}/{name}" not in MEMBERS:
        by_name = sorted(m for m in MEMBERS if m.split("/")[2] == name)
        if by_name:
            registered_teams = sorted({m.split("/")[1] for m in by_name}, key=int)
            if team in {"1", "2", "3", "4", "5", "6"}:
                if len(registered_teams) == 1:
                    errors.append(f"{team}구역이 아닌 {registered_teams[0]}구역으로 하세요.")
                else:
                    errors.append("구역을 확인해 주세요. 등록 구역: " + ", ".join(registered_teams))
        else:
            base_name = re.sub(r"[0-9]+$", "", name)
            numbering_matches = []
            for registered in MEMBERS:
                registered_org, registered_team, registered_name = registered.split("/")
                if (registered_org == "창조" and registered_team == team
                        and re.sub(r"[0-9]+$", "", registered_name) == base_name):
                    numbering_matches.append(registered_name)
            if len(numbering_matches) == 1:
                errors.append(f"넘버링 {numbering_matches[0]} 입니다")
            elif numbering_matches:
                errors.append("동명이인이 있습니다. 명단에서 본인 이름을 확인해 주세요: "
                              + ", ".join(sorted(numbering_matches)))
            else:
                errors.append(f"명단에 없는 이름입니다: {name!r}. 구역과 이름을 확인해 주세요.")

    if is_video:
        allowed = report_times(cycle_id)
        if time not in (*allowed, "그외"):
            errors.append(
                "이번 회차 허용 시간은 " + "·".join(allowed)
                + f"·그외입니다. 입력: {time!r}"
            )
        if time == "그외":
            if kind not in {"대체", "기도", "내복"}:
                errors.append(f"그외 보고는 {kind or '빈칸'}이 아닌 대체·기도·내복 중 하나로 하세요.")
            if kind in {"기도", "내복"}:
                if method != "대면":
                    errors.append(f"{kind} 보고는 {method or '빈칸'}이 아닌 대면으로 하세요.")
            elif method not in {"줌", "대면", "인시센"}:
                errors.append("대체 보고는 줌, 대면 또는 인시센으로 하세요.")
        elif time in allowed:
            if kind != "정시":
                errors.append(f"{time} 보고는 {kind or '빈칸'}이 아닌 정시로 하세요.")
            if method != "대면":
                errors.append(f"{method or '빈칸'}이 아닌 대면으로 하세요.")
        else:
            if kind not in {"정시", "대체", "기도", "내복"}:
                errors.append("영상 보고 구분은 정시·대체·기도·내복 중 하나로 하세요.")
            if method not in {"줌", "대면", "인시센"}:
                errors.append("대체 보고는 줌, 대면 또는 인시센으로 하세요.")
        if media != "영상":
            errors.append(f"{media or '빈칸'}이 아닌 영상으로 하세요.")
    else:
        if kind != "구두전달":
            errors.append(f"시간 없는 5항목 보고는 '구두전달'이어야 합니다. 입력: {kind!r}")
        if status not in ORAL_STATUSES:
            errors.append("구두전달의 마지막 항목은 연락두절·친분만남·말씀전달 중 하나여야 합니다.")
    return (member if not errors else None), label, errors



def suggest_report(raw, cycle_id):
    """확실히 고칠 수 있는 경우만 전체 수정안을 안내합니다. 저장에는 사용하지 않습니다."""
    line = raw.strip()
    parts = [part.strip() for part in line.split("/")]
    expected_count = 5 if "구두전달" in line or len(parts) == 5 else 7
    if len(parts) == expected_count and any(not part for part in parts):
        return None
    # 구분과 영상 항목이 붙은 경우: 기도인증 → 기도/영상
    if len(parts) == 6:
        time, org, team, name, combined, method = parts
        match = re.fullmatch(r"(정시|대체|기도|내복)(영상|인증)", combined)
        if match:
            kind = match.group(1)
            candidate = f"{time}/{org}/{team}/{name}/{kind}/영상/{method}"
            if validate_report_line(candidate, cycle_id)[0]:
                return candidate
    if len(parts) == 7:
        time, org, team, name, kind, media, method = parts
        member = f"{org}/{team}/{name}"
        if member in MEMBERS:
            if time == "그외" and kind in {"대체", "기도", "내복"}:
                if kind in {"기도", "내복"}:
                    method = "대면"
                elif method not in {"줌", "대면", "인시센"}:
                    return None
                candidate = f"{time}/{member}/{kind}/영상/{method}"
            elif time in report_times(cycle_id):
                candidate = f"{time}/{member}/정시/영상/대면"
            else:
                return None
            if validate_report_line(candidate, cycle_id)[0]:
                return candidate
    if len(parts) == 5:
        org, team, name, kind, status = parts
        member = f"{org}/{team}/{name}"
        if member in MEMBERS and status in ORAL_STATUSES:
            candidate = f"{member}/구두전달/{status}"
            if validate_report_line(candidate, cycle_id)[0]:
                return candidate
    # /나 공백만 잘못된 문구는 올바른 양식과 대조해 위치를 복구합니다.
    compact = re.sub(r"\s+", "", line).replace("/", "")
    matches = set()
    for member in MEMBERS:
        if member.replace("/", "") not in compact:
            continue
        candidates = [f"{time}/{member}/정시/영상/대면" for time in report_times(cycle_id)]
        candidates += [f"그외/{member}/대체/영상/{method}" for method in ("줌", "대면", "인시센")]
        candidates += [f"그외/{member}/{kind}/영상/대면" for kind in ("기도", "내복")]
        candidates += [f"{member}/구두전달/{status}" for status in ORAL_STATUSES]
        for candidate in candidates:
            if candidate.replace("/", "") == compact:
                matches.add(candidate)
    return next(iter(matches)) if len(matches) == 1 else None


def format_invalid_reports(invalid, cycle_id):
    lines = ["⚠️ 양식 틀린 사람", ""]
    for number, label, raw, reasons in invalid:
        lines.append(raw)
        corrected = suggest_report(raw, cycle_id)
        # 사용자가 지정한 기도인증 오류 안내 문구
        if "/기도인증/" in raw and corrected:
            lines.append("-> /를 넣어주세요. 인증이 아닌 기도입니다")
            lines.append("")
            continue
        if corrected:
            original_letters = re.sub(r"\s+", "", raw).replace("/", "")
            corrected_letters = corrected.replace("/", "")
            missing_slashes = raw.count("/") < corrected.count("/")
            if missing_slashes and original_letters == corrected_letters:
                lines.append("- /를 넣어주세요.")
            else:
                lines.append(f"->{corrected}")
                if missing_slashes:
                    lines.append("- /를 넣어주세요.")
        else:
            displayed = []
            for reason in reasons:
                if "뒤에 /가 없습니다" in reason or "앞에 /가 없습니다" in reason:
                    reason = "/를 넣어주세요."
                elif reason.startswith("/가 없거나 보고 내용이 빠져 있습니다"):
                    reason = "/와 빠진 내용을 확인해 주세요."
                elif "넘버링 " not in reason and "하세요" not in reason and "주세요" not in reason:
                    reason += " 수정해 주세요."
                if reason not in displayed:
                    displayed.append(reason)
            lines.extend(f"- {reason}" for reason in displayed)
        lines.append("")
    return "\n".join(lines).rstrip()


def parse_report_text(text, cycle_id):
    valid = set()
    invalid = []
    known_names = {m.split("/")[2] for m in MEMBERS}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        # 슬래시 없는 일반 제목은 건너뛰지만 보고로 보이는 줄은 오류로 안내
        if "/" not in line and "창조" not in line and not any(n in line for n in known_names):
            continue
        member, label, errors = validate_report_line(raw, cycle_id)
        if errors:
            invalid.append((number, label, line, errors))
        else:
            valid.add(member)
    return valid, invalid


async def send_chunk(message, text):
    for attempt in range(3):
        try:
            return await message.reply_text(text)
        except BadRequest:
            raise
        except NetworkError:
            if attempt == 2:
                raise
            await asyncio.sleep(1 + attempt)


async def reply_in_chunks(message, text):
    # 텔레그램 길이 제한을 넘지 않도록 긴 오류·명단을 분할
    remaining = text
    while remaining:
        if len(remaining) <= 1800:
            await send_chunk(message, remaining)
            break
        cut = remaining.rfind("\n", 0, 1800)
        if cut < 1:
            cut = 1800
        await send_chunk(message, remaining[:cut])
        remaining = remaining[cut:].lstrip("\n")



def member_sort_key(item):
    try:
        _, team, name = item.split("/", 2)
        return int(team), name
    except (ValueError, IndexError):
        return 999999, item


def get_current_cycle_id():
    now = datetime.now(KST)
    day = now.weekday()
    if day == 6:
        return f"SUN_MON_{now.date().isoformat()}"
    if day == 0:
        return f"SUN_MON_{(now - timedelta(days=1)).date().isoformat()}"
    if day == 2:
        return f"WED_THU_{now.date().isoformat()}"
    if day == 3:
        return f"WED_THU_{(now - timedelta(days=1)).date().isoformat()}"
    return None


def supabase_request(method, table_and_query, body=None, prefer=None):
    url = f"{SUPABASE_URL}/rest/v1/{table_and_query}"
    headers = {
        "apikey": SUPABASE_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "missing-report-bot/1.0",
    }
    if SUPABASE_KEY.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {SUPABASE_KEY}"
    if prefer:
        headers["Prefer"] = prefer
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url=url, data=data, headers=headers, method=method)
    # 조회와 중복 방지된 보고 저장만 재시도합니다.
    retries = method == "GET" or (method == "POST" and "ignore-duplicates" in (prefer or ""))
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                raw = response.read()
                return json.loads(raw.decode("utf-8")) if raw else None
        except urllib.error.HTTPError as exc:
            exc.close()
            logger.warning("Supabase HTTP %s", exc.code)
            if not retries or attempt == 2 or exc.code not in (408, 429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if not retries or attempt == 2:
                raise
        clock.sleep(1 + attempt)


def load_reported(cycle_id):
    query = urllib.parse.urlencode({"select": "member", "cycle_id": f"eq.{cycle_id}"})
    result = supabase_request("GET", f"reported_members?{query}")
    if result is None:
        return set()
    if not isinstance(result, list):
        raise RuntimeError("Supabase 응답 형식이 올바르지 않습니다.")
    return {str(row.get("member", "")).strip() for row in result
            if isinstance(row, dict) and str(row.get("member", "")).strip() in MEMBERS}


def add_reported_members(cycle_id, members):
    if not members:
        return
    rows = [{"cycle_id": cycle_id, "member": member}
            for member in sorted(members, key=member_sort_key)]
    query = urllib.parse.urlencode({"on_conflict": "cycle_id,member"})
    supabase_request("POST", f"reported_members?{query}", body=rows,
                     prefer="resolution=ignore-duplicates,return=minimal")


def delete_current_cycle(cycle_id):
    query = urllib.parse.urlencode({"cycle_id": f"eq.{cycle_id}"})
    supabase_request("DELETE", f"reported_members?{query}", prefer="return=minimal")


def calculate_missing(reported):
    return sorted(MEMBERS - reported, key=member_sort_key)


def make_missing_message(missing):
    if not missing:
        return ""
    lines = ["[미보고명단]"]
    current_team = None
    for person in missing:
        _, team, _ = person.split("/", 2)
        if current_team != team:
            lines.append(f"\n{team}구역")
            current_team = team
        lines.append(person)
    return "\n".join(lines)


async def send_not_active_message(message):
    await message.reply_text("📌 오늘은 보고 집계일이 아닙니다.\n\n집계일: 일요일·월요일 / 수요일·목요일")


def make_format_message(cycle_id):
    times = report_times(cycle_id)
    lines = ["📌 현재 회차 허용 양식", "", "그외/창조/3/이름/대체/영상/줌", "그외/창조/3/이름/대체/영상/인시센", "그외/창조/3/이름/대체/영상/대면", "그외/창조/3/이름/기도/영상/대면", "그외/창조/3/이름/내복/영상/대면"]
    lines.extend(f"{time}/창조/3/이름/정시/영상/대면" for time in times)
    lines.extend(["창조/3/이름/구두전달/연락두절", "창조/3/이름/구두전달/친분만남", "창조/3/이름/구두전달/말씀전달", "", "구역·이름은 등록 명단대로 작성하세요. 이름 뒤 숫자도 포함해야 합니다.", "한 줄에 한 사람씩 작성하고 / 앞뒤 공백은 넣지 마세요."])
    return "\n".join(lines)


# /myid는 사용 권한 설정 전에도 자기 자신의 숫자 ID만 확인할 수 있습니다.
async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.effective_chat.type == "private" and update.effective_user:
        await update.effective_message.reply_text(f"내 텔레그램 사용자 ID: {update.effective_user.id}")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    message = update.effective_message
    if message is None:
        return
    cycle_id = get_current_cycle_id()
    if cycle_id is None:
        await send_not_active_message(message)
        return
    await reply_in_chunks(message,
        "✅ 미보고 확인봇이 실행 중입니다.\n\n"
        "한 줄에 한 사람씩 전체 양식으로 보내 주세요.\n"
        "명단과 시간·구분·영상·방식이 모두 맞아야 완료 처리됩니다.\n"
        "틀린 보고는 이름과 오류 이유를 안내합니다.\n\n"
        "일요일·월요일은 같은 회차, 수요일·목요일은 같은 회차입니다.\n"
        "월요일·목요일에도 전날 기록이 유지됩니다.\n\n"
        "/target : 결과를 보낼 취합방 확인\n/reset : 현재 회차 기록 초기화\n/remove 창조/구역/이름 : 한 사람 보고 취소\n/myid : 내 텔레그램 숫자 ID 확인")
    await reply_in_chunks(message, make_format_message(cycle_id))



async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    message = update.effective_message
    if message is None:
        return
    cycle_id = get_current_cycle_id()
    if cycle_id is None:
        await send_not_active_message(message)
        return
    try:
        await asyncio.to_thread(delete_current_cycle, pending_id(cycle_id))
        await asyncio.to_thread(delete_current_cycle, cycle_id)
    except Exception:
        await message.reply_text("⚠️ 보고 기록 초기화 중 오류가 발생했습니다.")
        return
    await message.reply_text("♻️ 현재 회차 기록을 모두 초기화했습니다.\n전체 명단에서 새로 집계합니다.")


async def ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_allowed(update):
        await update.message.reply_text("✅ 봇 응답 정상")


async def publish(bot, text):
    while text:
        n = len(text) if len(text) <= 1800 else text.rfind("\n", 0, 1800)
        if n <= 0:
            n = 1800
        await bot.send_message(chat_id=int(TARGET), text=text[:n], disable_web_page_preview=True)
        text = text[n:].lstrip("\n")


# 개인 채팅에 스티커를 보내면 Render에 넣을 값만 안내한다.
STICKER = os.getenv("REPORT_STICKER_ID", "").strip()


def in_target(update):
    m = update.message
    return bool(m and m.chat.type in ("group", "supergroup")
                and str(m.chat.id) == TARGET and m.from_user
                and not m.from_user.is_bot and not m.sender_chat)


# 별도 회차 키에만 안내 대기 항목을 보관한다. 정상 집계에는 포함되지 않는다.
def pending_id(cycle):
    return "notice_" + cycle


def queue_notices(cycle, items):
    rows = [{"cycle_id": pending_id(cycle), "member": item} for item in sorted(items)]
    if rows:
        supabase_request("POST", "reported_members?on_conflict=cycle_id%2Cmember",
                         body=rows, prefer="resolution=ignore-duplicates,return=minimal")


def read_notices(cycle):
    q = urllib.parse.urlencode({"select":"member", "cycle_id":"eq." + pending_id(cycle)})
    return {row["member"] for row in supabase_request("GET", "reported_members?" + q)}


def unresolved(raw, saved, cycle):
    _, errors = parse_report_text(raw, cycle)
    if not errors:
        return []
    label = errors[0][1]
    matches = {m for m in MEMBERS if m == label or m.split("/")[-1] == label}
    if len(matches) == 1 and matches <= saved:
        return []
    return errors


async def announce(bot, cycle):
    saved = await asyncio.to_thread(load_reported, cycle)
    await publish(bot, make_missing_message(calculate_missing(saved)))
    pending = await asyncio.to_thread(read_notices, cycle)
    errors = []
    duplicate = set()
    for item in sorted(pending):
        if item.startswith("E|"):
            errors.extend(unresolved(item[2:], saved, cycle))
        elif item.startswith("D|") and item[2:] in saved:
            duplicate.add(item[2:])
    if errors:
        await publish(bot, format_invalid_reports(errors, cycle))
    if duplicate:
        await publish(bot, "ℹ️ 이미 보고 완료된 사람\n\n" + "\n".join(sorted(duplicate, key=member_sort_key)))
    if pending:
        await asyncio.to_thread(delete_current_cycle, pending_id(cycle))


async def sticker(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    if not m or not m.sticker or not m.from_user or str(m.from_user.id) != OWNER:
        return
    key = m.sticker.file_unique_id
    if is_allowed(update):
        privacy = (await context.bot.get_me()).can_read_all_group_messages
        await m.reply_text("REPORT_STICKER_ID\n" + key + "\n" +
                           ("현재 등록된 스티커입니다." if key == STICKER else "Render에 위 ID를 등록해 주세요.") +
                           ("\n그룹 개인정보 보호 모드 꺼짐" if privacy else "\n그룹 개인정보 보호 모드 켜짐 (관리자 봇은 수신 가능)"))
        return
    if (not in_target(update) or not STICKER or key != STICKER
            or getattr(m, "forward_origin", None) or getattr(m, "forward_date", None)):
        return
    cycle = get_current_cycle_id()
    if not cycle:
        return
    try:
        await announce(context.bot, cycle)
    except Exception:
        logger.exception("명단 처리 실패")
        await context.bot.send_message(chat_id=int(OWNER), text="⚠️ 미보고 조회 또는 취합방 전송 실패. 저장소와 전송 권한을 확인하세요.")


async def check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    private = is_allowed(update)
    if not private and not in_target(update):
        return
    message = update.message
    cycle_id = get_current_cycle_id()
    if not cycle_id:
        if private:
            await send_not_active_message(message)
        return
    text = re.sub(r"^/report(?:@\w+)?(?:\s+|$)", "", message.text or "", count=1)
    names = {m.split("/")[-1] for m in MEMBERS}
    def candidate(line):
        if "://" in line:
            return False
        return ((line.count("/") >= 3 and any(n in line for n in names)) or
                ("창조" in line and ("/" in line or any(n in line for n in names))))
    if "[미보고명단]" in text or "⚠️ 양식 틀린 사람" in text or "ℹ️ 이미 보고 완료된 사람" in text:
        return
    text = "\n".join(line for line in text.splitlines() if candidate(line))
    if not text:
        return
    valid, invalid = parse_report_text(text, cycle_id)
    try:
        already = set()
        if valid:
            saved = await asyncio.to_thread(load_reported, cycle_id)
            already = saved & valid
            if valid - saved:
                await asyncio.to_thread(add_reported_members, cycle_id, valid - saved)
                if valid - await asyncio.to_thread(load_reported, cycle_id):
                    raise RuntimeError("저장 확인 실패")
        seen = set()
        for line in text.splitlines():
            single, _ = parse_report_text(line, cycle_id)
            already |= single & seen
            seen |= single
        if not private:
            items = {"D|" + m for m in already}
            items.update("E|" + raw for _, _, raw, _ in invalid)
            if items:
                await asyncio.to_thread(queue_notices, cycle_id, items)
            return
        notices = []
        if invalid:
            notices.append(format_invalid_reports(invalid, cycle_id))
        if already:
            notices.append("ℹ️ 이미 보고 완료된 사람\n\n" + "\n".join(sorted(already, key=member_sort_key)))
        for notice in notices:
            await reply_in_chunks(message, notice)
    except Exception:
        logger.exception("보고 처리 실패")
        await context.bot.send_message(chat_id=int(OWNER), text="⚠️ 보고 저장 또는 안내 실패. 해당 보고를 확인해 주세요.")


def delete_reported_member(cycle_id, member):
    # 전체 명단이 아닌 현재 회차의 해당 사람 완료 기록만 삭제
    query = urllib.parse.urlencode({
        "cycle_id": f"eq.{cycle_id}",
        "member": f"eq.{member}",
    })
    supabase_request("DELETE", f"reported_members?{query}", prefer="return=minimal")


async def remove_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update):
        return
    message = update.effective_message
    if message is None:
        return
    cycle_id = get_current_cycle_id()
    if cycle_id is None:
        await send_not_active_message(message)
        return
    requested = " ".join(context.args).strip()
    if not requested:
        await message.reply_text(
            "📌 보고 완료 취소 방법\n/remove 창조/2/최건우\n\n"
            "현재 회차의 해당 사람만 취소하고 미보고 명단으로 돌립니다.\n"
            "이름만 입력해도 되지만 동명이인은 구역까지 입력해 주세요."
        )
        return
    if requested in MEMBERS:
        member = requested
    else:
        matches = sorted((m for m in MEMBERS if m.split("/")[2] == requested), key=member_sort_key)
        if len(matches) > 1:
            await reply_in_chunks(message, "⚠️ 같은 이름이 여러 명입니다. 아래 명단 중 하나를 구역까지 입력해 주세요.\n\n"
                                  + "\n".join(f"/remove {m}" for m in matches))
            return
        if not matches:
            await message.reply_text("⚠️ 명단에서 찾을 수 없습니다. 구역과 이름 뒤 숫자까지 정확히 입력해 주세요.\n예: /remove 창조/2/최건우")
            return
        member = matches[0]
    try:
        reported = await asyncio.to_thread(load_reported, cycle_id)
        if member not in reported:
            await message.reply_text(f"ℹ️ {member}님은 현재 회차에 저장된 보고 완료 기록이 없습니다.")
            return
        await asyncio.to_thread(delete_reported_member, cycle_id, member)
        updated = await asyncio.to_thread(load_reported, cycle_id)
    except Exception:
        await message.reply_text("⚠️ 보고 취소 또는 결과 확인 중 오류가 발생했습니다. 저장 상태를 확인해 주세요.")
        return
    if member in updated:
        await message.reply_text("⚠️ 해당 사람이 여전히 보고 완료 상태입니다. 새 보고가 들어왔는지 확인해 주세요.")
        return
    await message.reply_text(f"↩️ 보고 완료 취소\n\n{member}\n\n현재 회차의 미보고 명단으로 되돌렸습니다.")



async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    if context.error:
        if isinstance(update, Update) and update.effective_message and is_allowed(update):
            try:
                await update.effective_message.reply_text("⚠️ 처리 중 오류가 발생했습니다. 취합방을 확인해 주세요.")
            except Exception:
                logger.warning("오류 안내 전송 실패")
        logger.error("텔레그램 업데이트 처리 중 오류 발생", exc_info=(type(context.error), context.error, context.error.__traceback__))


def validate_environment():
    for name, value in (("BOT_TOKEN", TOKEN), ("WEBHOOK_URL", WEBHOOK_URL), ("SUPABASE_URL", SUPABASE_URL), ("SUPABASE_KEY", SUPABASE_KEY)):
        if not value:
            raise RuntimeError(f"{name} 환경변수가 설정되지 않았습니다.")
    if not SUPABASE_URL.startswith("https://"):
        raise RuntimeError("SUPABASE_URL은 https://로 시작해야 합니다.")
    if "/rest/v1" in SUPABASE_URL:
        raise RuntimeError("SUPABASE_URL에는 /rest/v1을 넣으면 안 됩니다.")
    if not (SUPABASE_KEY.startswith("sb_secret_") or SUPABASE_KEY.startswith("eyJ")):
        raise RuntimeError("SUPABASE_KEY에는 sb_secret_ 키 또는 service_role 키를 입력해야 합니다.")


UPDATES = ["message", "my_chat_member"]
WEBHOOK_PATH = "telegram"


def webhook_address():
    base = WEBHOOK_URL.rstrip("/")
    return base if base.endswith("/telegram") else base + "/telegram"


async def inspect_webhook(bot):
    info = await bot.get_webhook_info()
    if not info.url:
        logger.warning("웹훅 등록 누락, 재등록 시도")
        await bot.set_webhook(url=webhook_address(), secret_token=SECRET, allowed_updates=UPDATES,
                              drop_pending_updates=False)
        logger.info("웹훅 재등록 완료")
    elif info.url != webhook_address():
        logger.error("다른 웹훅 주소가 등록됨. 중복 실행 및 WEBHOOK_URL 확인 필요")
    elif not info.pending_update_count:
        logger.info("웹훅 등록 정상, 전달 대기 0건")
    elif info.pending_update_count:
        logger.warning("텔레그램 전달 대기 %d건, 최근 오류 시각 %s",
                       info.pending_update_count, info.last_error_date)


async def monitor(app):
    await asyncio.sleep(10)
    while True:
        if app.running:
            try:
                await asyncio.wait_for(inspect_webhook(app.bot), timeout=25)
            except Exception as exc:
                logger.warning("웹훅 확인 실패 (%s), 다음 주기에 재시도", type(exc).__name__)
        await asyncio.sleep(60)


import hashlib
import hmac
import signal
import tornado.web

# 배포 인스턴스가 바뀌어도 같은 값을 사용한다.
SECRET = hmac.new(TOKEN.encode(), b"report-bot/webhook/v1", hashlib.sha256).hexdigest()


class Health(tornado.web.RequestHandler):
    def get(self):
        self.set_header("Cache-Control", "no-store")
        if not self.settings["bot_app"].running:
            self.set_status(503)
            self.finish("starting")
            return
        self.finish("ok")

    head = get


class Receiver(tornado.web.RequestHandler):
    async def post(self):
        provided = self.request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(provided.encode(), SECRET.encode()):
            raise tornado.web.HTTPError(403)
        app = self.settings["bot_app"]
        if not app.running:
            raise tornado.web.HTTPError(503)
        try:
            update = Update.de_json(json.loads(self.request.body), app.bot)
            if update is None:
                raise ValueError
        except (ValueError, TypeError, KeyError, AttributeError):
            raise tornado.web.HTTPError(400)
        await app.update_queue.put(update)
        self.set_status(200)


def web_app(app):
    return tornado.web.Application([(r"/health/?", Health), (r"/telegram/?", Receiver)], bot_app=app)


def check_public_address():
    url = webhook_address().removesuffix("/telegram") + "/health"
    with urllib.request.urlopen(url, timeout=15) as response:
        return response.status == 200 and response.read(16) == b"ok"


async def keep_awake():
    await asyncio.sleep(20)
    while True:
        try:
            if await asyncio.to_thread(check_public_address):
                logger.info("공개 주소 /health 응답 정상")
                await asyncio.sleep(300)
                continue
            logger.warning("공개 주소 /health 응답 확인 필요")
        except Exception as exc:
            logger.warning("공개 주소 점검 실패 (%s)", type(exc).__name__)
        await asyncio.sleep(60)


async def serve(app):
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass
    server = web_app(app).listen(PORT, address="0.0.0.0")
    tasks = []
    try:
        async with app:
            await app.start()
            try:
                for attempt in range(4):
                    try:
                        await app.bot.set_webhook(url=webhook_address(), secret_token=SECRET,
                                                  allowed_updates=UPDATES, drop_pending_updates=False)
                        break
                    except NetworkError:
                        if attempt == 3:
                            raise
                        await asyncio.sleep(2 ** attempt)
                logger.info("웹훅 수신 시작, 공개 주소 점검 주기 5분")
                tasks = [asyncio.create_task(monitor(app)), asyncio.create_task(keep_awake())]
                await stop.wait()
            finally:
                server.stop()
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                await server.close_all_connections()
                await app.stop()
    finally:
        server.stop()


def main():
    validate_environment()
    if not WEBHOOK_URL.startswith("https://"):
        raise RuntimeError("Render Web Service 주소가 HTTPS인지 확인하세요.")
    app = (ApplicationBuilder().token(TOKEN)
           .connect_timeout(10).read_timeout(15)
           .updater(None).build())
    app.add_handler(CommandHandler("ping", ping))
    app.add_handler(CommandHandler("report", check))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & filters.Sticker.ALL, sticker))
    app.add_handler(CommandHandler("target", target_info))
    app.add_handler(ChatMemberHandler(joined, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(CommandHandler("reset", reset, filters=filters.UpdateType.MESSAGE))
    app.add_handler(CommandHandler("remove", remove_report, filters=filters.UpdateType.MESSAGE))
    app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & filters.TEXT & ~filters.COMMAND, check))
    app.add_error_handler(error_handler)
    logger.info("미보고 확인봇 웹훅 실행 시작")
    asyncio.run(serve(app))


if __name__ == "__main__":
    main()
