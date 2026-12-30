# Build versioned CatCats-v<version>.exe using PyInstaller
$Version = (python -c "import pet; print(pet.__version__)").Trim()
$ExeName = "CatCats-v$Version"

python -m PyInstaller --noconfirm --noconsole --onefile --add-data "assets;assets" --icon "assets\black\idle_0.png" --name $ExeName pet.py
if ($LASTEXITCODE -eq 0) {
    New-Item -ItemType Directory -Force -Path exe | Out-Null
    Copy-Item -Force "dist\$ExeName.exe" "exe\$ExeName.exe"
    Write-Output "Built exe\$ExeName.exe"
}
