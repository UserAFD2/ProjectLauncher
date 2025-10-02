import os
import json
import requests
import subprocess
import threading
import re

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QProgressBar,
    QVBoxLayout, QGridLayout, QHBoxLayout, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QPixmap

# Configuration
WEBSITE_NAME = "https://danielcode.me"
JSON_FILE_PATH = "versions.json"
GAMES = [
    {"name": "CardGame"},
]

installed_versions = {}
latest_versions = {}
exe_paths = {}
download_in_progress = {}
download_progress = {}
latest_info = {}


def get_local_version(game_name):
    if os.path.exists(JSON_FILE_PATH):
        with open(JSON_FILE_PATH, "r") as f:
            data = json.load(f)
            return data.get("projects", {}).get(game_name, {}).get("version")
    return None


def update_versions_json(project_name, version, exe_path):
    new_entry = {
        "installed": True,
        "version": version,
        "path": exe_path.replace("\\", "/")
    }
    if os.path.exists(JSON_FILE_PATH):
        with open(JSON_FILE_PATH, "r") as f:
            data = json.load(f)
    else:
        data = {"projects": {}}
    data["projects"][project_name] = new_entry
    with open(JSON_FILE_PATH, "w") as f:
        json.dump(data, f, indent=2)


def download_game(url, dest, version, name, update_callback):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    download_in_progress[name] = True
    download_progress[name] = 0

    with requests.get(url, stream=True) as r:
        total_length = r.headers.get('content-length')
        if total_length is None:
            with open(dest, "wb") as f:
                f.write(r.content)
        else:
            total_length = int(total_length)
            downloaded = 0
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        percent = int(downloaded / total_length * 100)
                        download_progress[name] = percent
                        update_callback(percent)

    update_versions_json(name, version, dest)
    installed_versions[name] = version
    exe_paths[name] = dest
    download_in_progress[name] = False

    # ✅ Delete older versions
    folder = os.path.dirname(dest)
    current_exe = os.path.basename(dest)

    for file in os.listdir(folder):
        if file.endswith(".exe") and file != current_exe:
            try:
                os.remove(os.path.join(folder, file))
                print(f"Deleted old version: {file}")
            except Exception as e:
                print(f"Failed to delete {file}: {e}")


def check_for_updates(game_name):
    try:
        response = requests.get(f"{WEBSITE_NAME}/game-launcher/{game_name.lower()}/version.json")
        info = response.json()
        version = info[game_name]["version"]
        latest_versions[game_name] = version
        latest_info[game_name] = info

        # Check local installed version from actual files
        local_version, exe_path = find_installed_exe(game_name)
        installed_versions[game_name] = local_version
        exe_paths[game_name] = exe_path
        
        return version
    except Exception as e:
        print(f"Error checking updates for {game_name}:", e)
        return None

def find_installed_exe(game_name):
    game_folder = os.path.join("games", game_name.lower())
    if not os.path.exists(game_folder):
        return None, None

    exe_files = [f for f in os.listdir(game_folder) if f.endswith(".exe") and f.startswith(game_name.lower())]

    version_pattern = re.compile(rf"{re.escape(game_name.lower())}-v([\d.]+)\.exe")

    versions = []
    for file in exe_files:
        match = version_pattern.match(file)
        if match:
            version_str = match.group(1)
            versions.append((version_str, os.path.join(game_folder, file)))

    if versions:
        # Sort by version (convert to tuple of integers for correct ordering)
        versions.sort(key=lambda x: tuple(map(int, x[0].split("."))), reverse=True)
        return versions[0]  # (version_str, path)

    return None, None



def launch_game(game_name):
    exe = exe_paths.get(game_name)
    if exe and os.path.exists(exe):
        try:
            subprocess.Popen([exe])
        except Exception as e:
            print(f"Error launching {game_name}:", e)


class GameTile(QWidget):
    def __init__(self, game_name):
        super().__init__()
        self.game_name = game_name
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.layout = QVBoxLayout()
        self.layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Title
        self.title = QLabel(game_name)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.layout.addWidget(self.title)

        # Version Status
        self.status = QLabel("Checking version...")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout.addWidget(self.status)

        # Game Image (added here)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setFixedHeight(180)
        self.image.setScaledContents(False)
        self.load_game_image()
        self.layout.addWidget(self.image)

        # Progress Bar
        self.progress = QProgressBar()
        self.progress.setFixedWidth(240)
        self.progress.setVisible(False)
        self.layout.addWidget(self.progress)

        # Buttons
        btn_row = QHBoxLayout()
        self.launch_btn = QPushButton("Launch")
        self.launch_btn.setFixedWidth(120)
        self.launch_btn.clicked.connect(self.try_launch)
        btn_row.addWidget(self.launch_btn)

        self.update_btn = QPushButton("Update")
        self.update_btn.setFixedWidth(120)
        self.update_btn.clicked.connect(self.try_update)
        btn_row.addWidget(self.update_btn)

        self.layout.addLayout(btn_row)
        self.setLayout(self.layout)

        # Refresh Timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_ui)
        self.timer.start(500)

        self.refresh_versions()

    def load_game_image(self):
        # Determine base path where images folder is located
        if hasattr(sys, '_MEIPASS'):
            # Running in PyInstaller bundle
            base_path = sys._MEIPASS
        else:
            # Running in normal Python script environment
            base_path = os.path.dirname(os.path.abspath(__file__))
    
        # Construct image path relative to base_path
        image_path = os.path.join(
            base_path,
            "images",
            f"{self.game_name.lower().replace(' ', '_')}.png"
        )
    
        if os.path.exists(image_path):
            pixmap = QPixmap(image_path)
            pixmap = pixmap.scaled(
                240, 140,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
        else:
            pixmap = QPixmap(240, 140)
            pixmap.fill(Qt.GlobalColor.lightGray)
    
        self.image.setPixmap(pixmap)

    def refresh_versions(self):
        check_for_updates(self.game_name)
        self.update_ui()

    def update_ui(self):
        installed = installed_versions.get(self.game_name)
        latest = latest_versions.get(self.game_name)
        exe = exe_paths.get(self.game_name)
        is_installed = installed and os.path.exists(exe)

        self.status.setText(f"Installed: {installed or 'None'} | Latest: {latest or '...' }")

        if is_installed:
            self.launch_btn.setEnabled(True)
        else:
            self.launch_btn.setEnabled(False)

        needs_update = installed != latest
        self.update_btn.setEnabled(needs_update and not download_in_progress.get(self.game_name, False))

        if not is_installed:
            update_txt = "Download"
        elif needs_update:
            update_txt = "Update"
        else:
            update_txt = "Up to Date"
        self.update_btn.setText(update_txt)

        # print(download_progress)
        if download_in_progress.get(self.game_name):
            self.progress.setVisible(True)
            self.progress.setValue(download_progress.get(self.game_name, 0))
        else:
            self.progress.setVisible(False)

    def try_launch(self):
        if latest_versions.get(self.game_name) != installed_versions.get(self.game_name):
            self.try_update()
        else:
            launch_game(self.game_name)

    def try_update(self):
        game_name = self.game_name
        version = latest_versions[game_name]
        exe = f"games/{game_name.lower()}/{game_name.lower()}-v{version}.exe"
        url = f"{WEBSITE_NAME}/game-launcher/{game_name.lower()}/{game_name.lower()}-v{version}.exe"

        def run():
            download_game(url, exe, version, game_name, self.progress.setValue)

        threading.Thread(target=run, daemon=True).start()


class Launcher(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Game Launcher")
        self.setFixedSize(600, 400)

        self.layout = QGridLayout()
        self.setLayout(self.layout)

        for i, game in enumerate(GAMES):
            tile = GameTile(game["name"])
            row = i // 3
            col = i % 3
            self.layout.addWidget(tile, row, col)


if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    window = Launcher()
    window.show()
    sys.exit(app.exec())
