#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试图标是否正确生成和应用
"""

import os
import subprocess

def test_icon():
    """测试图标功能"""
    print("🧪 测试图标功能...")
    
    # 检查图标文件
    if os.path.exists("slideshow_icon.ico"):
        file_size = os.path.getsize("slideshow_icon.ico")
        print(f"✅ 图标文件存在: slideshow_icon.ico ({file_size} bytes)")
        
        # 检查图标是否有效
        try:
            from PIL import Image
            icon = Image.open("slideshow_icon.ico")
            print(f"✅ 图标格式有效: {icon.format}, 尺寸: {icon.size}")
            
            # 获取所有帧（不同尺寸）
            try:
                frames = 0
                while True:
                    icon.seek(frames)
                    frames += 1
            except EOFError:
                pass
            print(f"✅ 图标包含 {frames} 个尺寸")
            
        except Exception as e:
            print(f"❌ 图标格式错误: {e}")
            return False
            
    else:
        print("❌ 图标文件不存在")
        return False
    
    # 测试PyInstaller命令
    print("\n🔨 测试PyInstaller命令...")
    cmd = [
        "pyinstaller", 
        "--version"
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            version = result.stdout.strip()
            print(f"✅ PyInstaller 可用: {version}")
        else:
            print(f"❌ PyInstaller 错误: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ PyInstaller 不可用: {e}")
        return False
    
    # 测试完整构建命令（不实际执行）
    icon_path = os.path.abspath("slideshow_icon.ico")
    build_cmd = f'pyinstaller --onefile --windowed --icon="{icon_path}" --name="幻灯片播放器" slideshow_player.py'
    print(f"\n📋 推荐构建命令:")
    print(f"   {build_cmd}")
    
    return True

if __name__ == "__main__":
    if test_icon():
        print("\n🎉 图标测试通过！可以正常构建")
    else:
        print("\n❌ 图标测试失败，请检查问题")
