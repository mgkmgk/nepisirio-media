"""Check schedule.json and publish any due posts not yet in published.json."""

import datetime
import json
import pathlib
import subprocess
import sys


REPO_BASE = "https://raw.githubusercontent.com/mgkmgk/nepisirio-media/main"


def main() -> None:
    root = pathlib.Path(__file__).resolve().parent
    schedule_file = root / "schedule.json"
    published_file = root / "published.json"

    schedule = json.loads(schedule_file.read_text(encoding="utf-8")) if schedule_file.exists() else []
    published = json.loads(published_file.read_text(encoding="utf-8")) if published_file.exists() else []
    published_set = set(published)

    now = datetime.datetime.now(datetime.timezone.utc)
    changed = False

    for item in schedule:
        post_dir = item["post_dir"].strip("/")
        if post_dir in published_set:
            continue
        publish_at = datetime.datetime.fromisoformat(item["publish_at"])
        if publish_at.tzinfo is None:
            publish_at = publish_at.replace(tzinfo=datetime.timezone(datetime.timedelta(hours=3)))
        if now >= publish_at.astimezone(datetime.timezone.utc):
            print(f"Zaman geldi: {post_dir} yayinlaniyor...")
            cmd = [
                sys.executable,
                str(root / "publish_carousel.py"),
                "--post-dir",
                str(root / post_dir),
                "--public-base-url",
                f"{REPO_BASE}/{post_dir}",
            ]
            subprocess.run(cmd, check=True)
            published.append(post_dir)
            published_set.add(post_dir)
            changed = True

    if changed:
        published_file.write_text(json.dumps(published, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("published.json guncellendi.")
    else:
        print("Simdilik yayinlanacak yeni gonderi yok.")


if __name__ == "__main__":
    main()
