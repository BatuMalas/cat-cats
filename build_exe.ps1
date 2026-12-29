# Build CatCats.exe using PyInstaller
python -m PyInstaller --noconfirm --noconsole --onefile --add-data "assets;assets" --icon "assets\black\idle_0.png" --name CatCats pet.py
