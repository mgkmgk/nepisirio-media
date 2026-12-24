"""Publish an Instagram Carousel post via the official Instagram Graph API."""

import argparse
import os
import pathlib
import sys
import time
import requests

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

API_VERSION = "v21.0"
BASE_URL = f"https://graph.facebook.com/{API_VERSION}"


def load_env(env_path: pathlib.Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def wait_until_ready(container_id: str, token: str, timeout_s: int = 90) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        r = requests.get(
            f"{BASE_URL}/{container_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()
        code = data.get("status_code")
        if code == "FINISHED":
            return
        if code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Container {container_id} failed: {data}")
        time.sleep(2)
    raise TimeoutError(f"Container {container_id} timed out")


def publish_carousel(ig_user_id: str, token: str, image_urls: list[str], caption: str) -> str:
    if not (2 <= len(image_urls) <= 10):
        raise ValueError("Instagram carousel requires between 2 and 10 images.")

    children_ids: list[str] = []
    for idx, url in enumerate(image_urls, start=1):
        print(f"[{idx}/{len(image_urls)}] Slayt yukleniyor...")
        r = requests.post(
            f"{BASE_URL}/{ig_user_id}/media",
            data={
                "image_url": url,
                "is_carousel_item": "true",
                "access_token": token,
            },
            timeout=30,
        )
        if not r.ok:
            raise RuntimeError(f"Slide {idx} error: {r.status_code} {r.text}")
        cid = r.json()["id"]
        wait_until_ready(cid, token)
        children_ids.append(cid)

    print("Carousel kapsayicisi olusturuluyor...")
    parent = requests.post(
        f"{BASE_URL}/{ig_user_id}/media",
        data={
            "media_type": "CAROUSEL",
            "children": ",".join(children_ids),
            "caption": caption,
            "access_token": token,
        },
        timeout=30,
    )
    if not parent.ok:
        raise RuntimeError(f"Carousel container error: {parent.status_code} {parent.text}")
    parent_id = parent.json()["id"]
    wait_until_ready(parent_id, token)

    print("Instagram'da yayinlaniyor...")
    pub = requests.post(
        f"{BASE_URL}/{ig_user_id}/media_publish",
        data={"creation_id": parent_id, "access_token": token},
        timeout=30,
    )
    if not pub.ok:
        raise RuntimeError(f"Publish error: {pub.status_code} {pub.text}")
    return pub.json()["id"]


def notify_telegram(bot_token: str, chat_id: str, message: str) -> None:
    if not bot_token or not chat_id:
        return
    r = requests.post(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        json={"chat_id": chat_id, "text": message, "disable_web_page_preview": True},
        timeout=15,
    )
    if r.ok:
        print("Telegram bildirimi gonderildi.")
    else:
        print(f"UYARI: Telegram bildirimi gonderilemedi: {r.status_code} {r.text}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish an Instagram Carousel from a post folder.")
    parser.add_argument("--post-dir", required=True, help="Path to post directory (e.g. posts/day_01)")
    parser.add_argument("--public-base-url", required=True, help="Public HTTPS base URL pointing to the post directory")
    args = parser.parse_args()

    root = pathlib.Path(__file__).resolve().parent
    env = load_env(root / ".env")
    token = os.environ.get("IG_ACCESS_TOKEN") or env.get("IG_ACCESS_TOKEN", "")
    if not token or token == "BURAYA_TOKENI_YAPISTIR":
        print("HATA: .env dosyasinda IG_ACCESS_TOKEN tanimli degil.", file=sys.stderr)
        sys.exit(1)

    ig_user_id = os.environ.get("IG_USER_ID") or env.get("IG_USER_ID", "")
    if not ig_user_id:
        me = requests.get(
            f"{BASE_URL}/me/assigned_instagram_accounts",
            params={"fields": "id,username", "access_token": token},
            timeout=15,
        )
        me.raise_for_status()
        accounts = me.json().get("data", [])
        if not accounts:
            print("HATA: System User'a atanmis Instagram hesabi bulunamadi.", file=sys.stderr)
            sys.exit(1)
        ig_user_id = str(accounts[0]["id"])

    post_dir = pathlib.Path(args.post_dir).resolve()
    slides = sorted(post_dir.glob("slide_*.png"))
    if not slides:
        print(f"HATA: {post_dir} icinde slide_*.png bulunamadi.", file=sys.stderr)
        sys.exit(1)

    caption_file = post_dir / "caption.txt"
    caption = caption_file.read_text(encoding="utf-8").strip() if caption_file.exists() else ""

    base = args.public_base_url.rstrip("/")
    urls = [f"{base}/{slide.name}" for slide in slides]
    media_id = publish_carousel(ig_user_id, token, urls, caption)
    print(f"BASARILI! Yayinlanan gonderi ID: {media_id}")

    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN") or env.get("TELEGRAM_BOT_TOKEN", "")
    tg_chat_id = os.environ.get("TELEGRAM_CHAT_ID") or env.get("TELEGRAM_CHAT_ID", "")
    first_line = caption.splitlines()[0] if caption else post_dir.name
    notify_telegram(
        tg_token,
        tg_chat_id,
        f"✅ @nepisirio yeni gönderi yayınlandı!\n\n📌 {first_line}\n🆔 Medya ID: {media_id}\n🔗 https://www.instagram.com/nepisirio/",
    )


if __name__ == "__main__":
    main()
