#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建幻灯片播放器图标
"""

from PIL import Image, ImageDraw
import math

def create_slideshow_icon():
    """创建幻灯片播放器图标"""
    size = 256
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # 背景渐变圆形
    center = size // 2
    radius = center - 16
    
    # 创建渐变背景
    for i in range(radius):
        alpha = int(255 * (1 - i / radius))
        color = (41, 98, 255, min(255, alpha + 100))
        draw.ellipse([center-radius+i, center-radius+i, 
                     center+radius-i, center+radius-i], 
                    fill=color)
    
    # 主背景圆
    draw.ellipse([center-radius, center-radius, 
                 center+radius, center+radius], 
                fill=(41, 98, 255, 255), 
                outline=(25, 60, 200, 255), width=3)
    
    # 内层发光效果
    inner_radius = radius - 20
    draw.ellipse([center-inner_radius, center-inner_radius,
                 center+inner_radius, center+inner_radius],
                fill=(70, 130, 255, 100))
    
    # 播放按钮（三角形）
    triangle_size = 60
    triangle_center_x = center + 8  # 稍微右移，视觉上更居中
    triangle_center_y = center
    
    # 计算三角形顶点
    points = []
    for i in range(3):
        angle = i * 2 * math.pi / 3 + math.pi / 2  # 旋转90度让三角形向右
        x = triangle_center_x + triangle_size * math.cos(angle)
        y = triangle_center_y + triangle_size * math.sin(angle)
        points.append((x, y))
    
    # 绘制播放按钮阴影
    shadow_points = [(x+2, y+2) for x, y in points]
    draw.polygon(shadow_points, fill=(0, 0, 0, 80))
    
    # 绘制播放按钮
    draw.polygon(points, fill=(255, 255, 255, 255))
    
    # 添加高光效果
    highlight_points = [(x-1, y-1) for x, y in points[:2]] + [points[2]]
    draw.polygon(highlight_points, fill=(255, 255, 255, 150))
    
    # 添加装饰性图片帧
    frame_positions = [
        (center - 80, center - 100, 40, 30),  # 左上小框
        (center + 40, center - 90, 35, 25),   # 右上小框
        (center - 70, center + 60, 45, 35),   # 左下小框
    ]
    
    for x, y, w, h in frame_positions:
        # 图片框阴影
        draw.rectangle([x+2, y+2, x+w+2, y+h+2], fill=(0, 0, 0, 40))
        # 图片框
        draw.rectangle([x, y, x+w, y+h], fill=(255, 255, 255, 200), 
                      outline=(255, 255, 255, 255), width=2)
        # 图片内容（渐变）
        for i in range(h-4):
            alpha = int(150 * (1 - i / h))
            draw.rectangle([x+2, y+2+i, x+w-2, y+3+i], 
                          fill=(180, 220, 255, alpha))
    
    return img

def main():
    """主函数"""
    try:
        print("🎨 正在创建图标...")
        icon = create_slideshow_icon()
        
        # 保存为ICO文件（多尺寸，确保与Windows兼容）
        icon_path = "slideshow_icon.ico"
        # 先保存为PNG，再转换为ICO确保兼容性
        temp_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
        
        # 创建不同尺寸的图标
        icon_images = []
        for size in temp_sizes:
            resized_icon = icon.resize(size, Image.Resampling.LANCZOS)
            icon_images.append(resized_icon)
        
        # 保存为ICO格式
        icon_images[0].save(icon_path, format='ICO', sizes=temp_sizes, 
                           append_images=icon_images[1:])
        
        print(f"✅ 图标已创建: {icon_path}")
        return icon_path
        
    except ImportError:
        print("❌ 需要安装 Pillow: pip install Pillow")
        return None
    except Exception as e:
        print(f"❌ 创建图标失败: {e}")
        return None

if __name__ == "__main__":
    main()
