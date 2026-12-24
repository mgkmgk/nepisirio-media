"""Verify Instagram API token and fetch IG User ID without printing secrets."""

import os
import pathlib
import requests
import truststore

truststore.inject_into_ssl()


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


def main() -> None:
    root = pathlib.Path(__file__).resolve().parent
    env = load_env(root / ".env")
    token = os.environ.get("IG_ACCESS_TOKEN") or env.get("IG_ACCESS_TOKEN", "")
    if not token or token == "BURAYA_TOKENI_YAPISTIR":
        print("HATA: .env dosyasindaki IG_ACCESS_TOKEN alanina token'inizi yapistirin.")
        return

    # 1) Try Facebook Graph endpoint first for EAA... tokens (Unified / Business Login)
    if token.startswith("EAA"):
        fb_me = requests.get(
            "https://graph.facebook.com/v21.0/me",
            params={"fields": "id,name", "access_token": token},
            timeout=15,
        )
        fb_pages = requests.get(
            "https://graph.facebook.com/v21.0/me/accounts",
            params={"fields": "id,name,instagram_business_account{id,username}", "access_token": token},
            timeout=15,
        )
        if fb_me.ok:
            print("META TOKEN DOGRULANDI (graph.facebook.com):", fb_me.json())
        else:
            print("META /me yaniti:", fb_me.status_code, fb_me.text)
        if fb_pages.ok:
            pages = fb_pages.json().get("data", [])
            print(f"Bagli Sayfalar ({len(pages)} adet):")
            for page in pages:
                ig = page.get("instagram_business_account")
                print(f"  - Sayfa: {page.get('name')} (ID: {page.get('id')}) -> IG: {ig}")
        else:
            print("Sayfalar alinamadi:", fb_pages.status_code, fb_pages.text)

        # Also check permissions
        perms = requests.get(
            "https://graph.facebook.com/v21.0/me/permissions",
            params={"access_token": token},
            timeout=15,
        )
        if perms.ok:
            granted = [p["permission"] for p in perms.json().get("data", []) if p.get("status") == "granted"]
            print("Izinler:", ", ".join(granted))
        return

    # 2) Instagram Login endpoint (IGA... tokens)
    resp = requests.get(
        "https://graph.instagram.com/v21.0/me",
        params={"fields": "user_id,username,account_type", "access_token": token},
        timeout=15,
    )
    if resp.ok:
        data = resp.json()
        print("BAGLANTI BASARILI (graph.instagram.com):")
        print(f"  Kullanici Adi : @{data.get('username')}")
        print(f"  IG User ID    : {data.get('user_id') or data.get('id')}")
        print(f"  Hesap Turu    : {data.get('account_type')}")
        return

    print("HATA:", resp.status_code, resp.text)


if __name__ == "__main__":
    main()
