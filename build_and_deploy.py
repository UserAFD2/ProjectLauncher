import subprocess
import shutil
import json
from pathlib import Path

def build_launcher(version):
    exe_name = f"project_installer-v{version}.exe"  # Name your output exe here
    icon_path = r"icons\launcher_icon.ico"  # Change to your icon if you have one, or remove this line
    source_script = r"main.py"  # Your main launcher script filename (adjust this)

    # Example add-data: add images and games folder if needed
    # Format for --add-data: "src_path;dest_path" (on Windows, separate with ;)
    add_data = [
        "images;images",
        "games;games",
        "versions.json;."  # Include your json if used at runtime
    ]

    add_data_params = []
    for item in add_data:
        add_data_params.append(f"--add-data={item}")

    # Build PyInstaller command
    cmd = [
        "pyinstaller",
        "--onefile",
        "--windowed",  # No console window
        f"--name=project_installer-v{version}",
        # f"--icon={icon_path}",  # uncomment if you have an icon file
        *add_data_params,
        source_script,
    ]

    print(f"Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)

    # Check and move exe from dist/
    dist_path = Path("dist") / exe_name
    if not dist_path.exists():
        raise FileNotFoundError(f"Expected exe not found at {dist_path}")


if __name__ == "__main__":
    user_version = input("Enter the new version number (e.g., 0.1): ").strip()
    build_launcher(user_version)
