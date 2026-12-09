"""캘린더 일정(참석자 메일 도메인 + 미팅명)으로 Gmail 라벨을 자동으로 정한다. 미리 입력할 것은 없다.

- 외부 참석자가 없으면            → 미팅녹취/내부
- 외부 참석자가 있으면            → 미팅녹취/<고객사명>  (외부 회사가 둘이면 라벨도 둘)
    고객사명은 자동으로 만든다.
    1) 미팅명에 도메인 이름이 들어 있으면 미팅명에 적힌 그대로   acme-korea.com + "ACME 광고 미팅" → ACME
    2) 아니면 도메인에서 회사 부분만                          initech.co.kr → initech
    한 번 정해진 이름은 기억해 두고(learned) 같은 회사의 다음 미팅에도 똑같이 쓴다. 라벨이 갈라지지 않게.
- gmail·naver 같은 개인 메일만 있으면 → 미팅녹취/미분류 (고객사 라벨이 따로 있으면 생략)
- 캘린더 일정 없이 녹음했으면       → labels.no_event
- 설정 파일 domain_labels에 적어 둔 도메인은 그 이름을 우선 쓴다 (선택 사항).
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

log = logging.getLogger(__name__)

# 회의실·그룹 캘린더 등 사람이 아닌 주소
_IGNORED_DOMAINS = {"resource.calendar.google.com", "group.calendar.google.com", "group.v.calendar.google.com"}

# 개인 메일 서비스: 회사를 알 수 없으므로 '미분류'
FREE_MAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "naver.com", "daum.net", "hanmail.net", "kakao.com", "nate.com",
    "outlook.com", "hotmail.com", "live.com", "msn.com", "icloud.com", "me.com", "mac.com",
    "yahoo.com", "yahoo.co.kr", "proton.me", "protonmail.com", "aol.com",
}

# co.kr, com.au 처럼 두 단계로 된 국가 도메인의 두 번째 단계
_SECOND_LEVEL = {"co", "or", "ne", "ac", "go", "re", "pe", "com", "net", "org", "gov", "edu", "ltd", "plc"}

# 도메인 안에서 회사 이름이 아닌 흔한 단어 (acme-korea → acme)
_GENERIC_WORDS = {
    "korea", "kr", "global", "group", "corp", "corporation", "inc", "co", "company", "official", "hq",
    "intl", "international", "world", "team", "mail", "the",
}


def _domain(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower().strip() if "@" in email else ""


def base_domain(domain: str) -> str:
    """등록 도메인: mail.kr.abcbeauty.co.kr → abcbeauty.co.kr"""
    parts = [p for p in domain.lower().split(".") if p]
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in _SECOND_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def company_key(domain: str) -> str:
    """도메인에서 회사 부분: acme-korea.com → acme-korea"""
    return base_domain(domain).split(".")[0]


def name_from_title(key: str, title: str) -> str | None:
    """미팅명에 회사 이름이 영문으로 들어 있으면 미팅명에 적힌 표기 그대로 돌려준다."""
    if not title:
        return None
    words = [w for w in re.split(r"[-_]", key) if w]
    core = [w for w in words if w not in _GENERIC_WORDS] or words
    candidates = {"".join(words), " ".join(words), "-".join(words), "".join(core), " ".join(core), *core}
    for cand in sorted(candidates, key=len, reverse=True):
        if len(cand) < 2:
            continue
        m = re.search(rf"(?<![A-Za-z0-9]){re.escape(cand)}(?![A-Za-z0-9])", title, re.IGNORECASE)
        if m:
            return m.group(0)
    return None


def _lookup(domain: str, mapping: dict[str, str]) -> str | None:
    """설정 파일 매핑: 정확히 일치하거나 상위 도메인이 일치하면(mail.abc.com → abc.com) 그 이름."""
    parts = domain.split(".")
    for i in range(len(parts) - 1):
        cand = ".".join(parts[i:])
        if cand in mapping:
            return mapping[cand]
    return None


def _is_internal(domain: str, internal: set[str]) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in internal)


def external_domains(meeting: dict, cfg: dict, my_email: str = "") -> list[str]:
    """참석자 중 회사 밖(내 메일 도메인·internal_domains가 아닌) 도메인들. 일정이 없는 미팅은 빈 목록."""
    if not meeting:
        return []
    internal = set(cfg.get("internal_domains") or [])
    if my_email:
        internal.add(_domain(my_email))
    return sorted(
        {
            d
            for d in (_domain(e) for e in participant_emails(meeting))
            if d and d not in _IGNORED_DOMAINS and not _is_internal(d, internal)
        }
    )


def is_external(meeting: dict | None, cfg: dict, my_email: str = "") -> bool:
    """외부 미팅인지: 캘린더 일정·콘솔 미팅에 회사 밖 참석자가 있으면 True."""
    return bool(meeting) and meeting.get("source") in ("calendar", "console") and bool(
        external_domains(meeting, cfg, my_email)
    )


def participant_emails(meeting: dict) -> list[str]:
    emails = [a.get("email", "") for a in meeting.get("attendees", [])]
    org = (meeting.get("organizer") or {}).get("email", "")
    if org:
        emails.append(org)
    return [e for e in emails if e]


def classify(meeting: dict, cfg: dict, my_email: str = "", learned: dict[str, str] | None = None) -> list[str]:
    """하위 라벨 이름 목록 (예: ['ACME'] 또는 ['내부']).

    learned를 넘기면 이미 정해 둔 회사 이름을 쓰고, 새로 정한 이름을 거기에 추가한다.
    """
    lcfg = cfg["labels"]
    if meeting.get("source") not in ("calendar", "console") or (
        meeting.get("source") == "console" and not meeting.get("attendees")
    ):
        return [lcfg["no_event"]]
    mapping = cfg.get("domain_labels") or {}
    learned = learned if learned is not None else {}
    unclassified = lcfg["unclassified"]

    external = external_domains(meeting, cfg, my_email)
    if not external:
        return [lcfg["internal"]]

    names: list[str] = []
    for d in external:
        name = _lookup(d, mapping)
        if name is None and base_domain(d) in FREE_MAIL_DOMAINS:
            name = unclassified
        if name is None and lcfg.get("unmapped_policy", "auto") == "unclassified":
            name = unclassified
        if name is None:
            key = base_domain(d)
            name = learned.get(key)
            if name is None:
                name = name_from_title(company_key(d), meeting.get("title", "")) or company_key(d)
                learned[key] = name
        if name not in names:
            names.append(name)
    # 고객사 라벨이 따로 있으면 '미분류'는 붙이지 않는다 (예: 고객사 + 개인 gmail 참석자)
    real = [n for n in names if n != unclassified]
    return real or names


def per_client(cfg: dict) -> bool:
    return bool(cfg["labels"].get("per_client", False))


def full_label_names(sub_labels: list[str], cfg: dict) -> list[str]:
    """메일에 붙일 라벨. 기본은 '미팅녹취' 하나. per_client를 켜면 미팅녹취/고객사명도 함께."""
    root = cfg["labels"]["root"]
    if not per_client(cfg):
        return [root]
    names = [f"{root}/{s.replace('/', '-')}" for s in sub_labels]
    if cfg["labels"].get("also_apply_root", True):
        names.insert(0, root)
    return names


# ---------------------------------------------------------------- 기억해 둔 회사 이름

def load_learned(path: Path) -> dict[str, str]:
    try:
        return {str(k): str(v) for k, v in json.loads(path.read_text(encoding="utf-8")).items()}
    except FileNotFoundError:
        return {}
    except Exception:
        log.warning("라벨 이름 기록(%s)을 읽지 못해 새로 시작합니다", path, exc_info=True)
        return {}


def save_learned(path: Path, learned: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(learned, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)
