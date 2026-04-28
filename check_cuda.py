import torch
import sys

def check_cuda():
    print("PyTorch version:", torch.__version__)
    print("CUDA available:", torch.cuda.is_available())
    if torch.cuda.is_available():
        print("CUDA version:", torch.version.cuda)
        print("GPU device name:", torch.cuda.get_device_name(0))
    else:
        print("CUDA is not available. Checking why...")
        if not hasattr(torch, 'cuda'):
            print("PyTorch was not built with CUDA support.")
        elif not torch.cuda.is_available():
            print("CUDA is not available, even though PyTorch was built with CUDA support.")
            if sys.platform.startswith('win'):
                print("On Windows, make sure you have the appropriate CUDA toolkit installed.")
            elif sys.platform.startswith('linux'):
                print("On Linux, make sure CUDA libraries are in your LD_LIBRARY_PATH.")
        print("Python executable:", sys.executable)
        print("PyTorch library path:", torch.__file__)

if __name__ == "__main__":
    check_cuda()
