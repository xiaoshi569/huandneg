@echo off
chcp 65001 >nul
title 构建可执行文件
echo 🎬 构建幻灯片播放器
echo ================
echo.

echo 📦 安装依赖...
pip install Pillow pyinstaller

echo 🎨 创建图标...
python icon.py

echo 🔨 开始构建...
if exist "slideshow_icon.ico" (
    echo 使用自定义图标构建...
    echo 图标文件路径: %cd%\slideshow_icon.ico
    pyinstaller --onefile --windowed --icon="%cd%\slideshow_icon.ico" --name="幻灯片播放器" --clean slideshow_player.py
) else (
    echo 使用默认图标构建...
    pyinstaller --onefile --windowed --name="幻灯片播放器" --clean slideshow_player.py
)

if exist "dist\幻灯片播放器.exe" (
    echo.
    echo ✅ 构建成功！
    echo 📁 文件位置: dist\幻灯片播放器.exe
    echo.
    echo 💡 现在可以将这个exe文件复制到其他电脑使用
) else (
    echo.
    echo ❌ 构建失败
)

echo.
pause
