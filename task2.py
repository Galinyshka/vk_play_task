import winreg
import os
import re
import requests

def get_steam_path():
    '''Функция для нахождения места установки стима'''
    registry_paths = [
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
    ]

    for root, subkey, value_name in registry_paths:
        try:
            with winreg.OpenKey(root, subkey) as key:
                steam_path, _ = winreg.QueryValueEx(key, value_name)

            if steam_path and os.path.exists(steam_path):
                return steam_path

        except (FileNotFoundError, OSError, PermissionError):
            continue

    return None


game_names_cache = {}

def get_game_name(appid):
    '''Функция для получения названия игры по App ID'''
    if appid in game_names_cache:
        return game_names_cache[appid]
    
    url = f"https://store.steampowered.com/api/appdetails?appids={appid}"
    
    try:
        response = requests.get(url)
        response.raise_for_status() 

        data = response.json()  

        if data.get(str(appid), {}).get('success'):
            name = data[str(appid)]['data']['name']
            game_names_cache[appid] = name
            return name

    except (requests.RequestException, ValueError):
        pass
    
    return f"AppID {appid}"


def steam_monitoring(interval=60):
    steam_path = get_steam_path()
    if not steam_path:
        print("Steam not found.")
        return

    log_file = os.path.join(steam_path, "logs", "content_log.txt")
    if not os.path.exists(log_file):
        print("Log-file not found.")
        return

    state = "WAITING"
    appid = None
    game_name = None
    last_speed_time = 0

    print("Ожидание начала загрузки.")

    with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
        f.seek(0, 2)

        while True:
            line = f.readline()
            if not line:
                time.sleep(1)
                continue

            line = line.strip()

            log_time = re.search(r"\[(.*?)\]", line)
            time = log_time.group(1) if log_time else time.strftime("%H:%M:%S")

            if state == "WAITING" and "App update changed" in line and "Downloading" in line:
                log_app = re.search(r"AppID (\d+)", line)
                if not log_app:
                    continue

                appid = int(log_app.group(1))
                game_name = get_game_name(appid)

                print(f"[{time}] Загрузка: {game_name}")
                state = "DOWNLOADING"
                continue

            if state == "WAITING":
                continue

            if "Suspended" in line or "update canceled" in line:
                if state != "PAUSE":
                    print(f"[{time}] Загрузка на паузе: {game_name}")
                    state = "PAUSE"
                continue
            
            log_speed = re.search(r"Current download rate: ([\d.]+) Mbps", line)
            if log_speed:
                speed = float(log_speed.group(1))
                now = time.time()

                if speed > 0 and state == "PAUSED":
                    print(f"[{time}] Загрузка возобновлена: {game_name}")
                    state = "DOWNLOADING"

                if state == "DOWNLOADING" and now - last_speed_time >= interval:
                    print(f"[{time}] Скорость загрузки: {speed:.2f} Mbps")
                    last_speed_time = now
                continue

            if "Fully Installed" in line:
                print(f"[{time}] Загрузка завершена: {game_name}")
                break

if __name__ == "__main__":
    steam_monitoring()
