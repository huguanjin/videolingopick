import os
import shutil

def move_latest_folder_contents(src_dir='YouTube_Vedios', dest_dir='output'):
    # 检查目标目录是否为空
    if os.listdir(dest_dir):
        print(f"Output directory '{dest_dir}' is not empty. Please process the files in the output directory first.")
        return None

    # 获取所有文件夹
    folders = [os.path.join(src_dir, folder) for folder in os.listdir(src_dir) if os.path.isdir(os.path.join(src_dir, folder))]
    
    if not folders:
        print("No folders found in the source directory.")
        return None
    
    # 根据修改时间排序，选择最新的文件夹
    latest_folder = max(folders, key=os.path.getmtime)
    
    # 获取最新文件夹中的所有文件
    files = [os.path.join(latest_folder, file) for file in os.listdir(latest_folder)]
    
    if not files:
        print(f"No files found in the latest folder: {latest_folder}")
        return None
    
    # 确保目标目录存在
    os.makedirs(dest_dir, exist_ok=True)
    
    # 将文件剪切到目标目录
    for file in files:
        shutil.move(file, dest_dir)
    
    # 删除源文件夹
    shutil.rmtree(latest_folder)
    
    print(f"Moved contents of {latest_folder} to {dest_dir} and deleted {latest_folder}.")
    return files  # 返回移动的文件列表

# 示例调用
if __name__ == '__main__':
    move_latest_folder_contents()