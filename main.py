import os
import sys
import ctypes

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

def main():
    if not is_admin():
        # Relaunch script as administrator
        print("[Launcher] Administrator privileges required. Prompting User Account Control (UAC)...")
        script = os.path.abspath(sys.argv[0])
        params = " ".join([f'"{arg}"' for arg in sys.argv[1:]])
        
        # Relaunch python executable with current script and arguments
        # Using "runas" verb will trigger UAC prompt
        try:
            ret = ctypes.windll.shell32.ShellExecuteW(
                None, 
                "runas", 
                sys.executable, 
                f'"{script}" {params}', 
                None, 
                1
            )
            if int(ret) > 32:
                print("[Launcher] Relaunched as administrator successfully.")
                sys.exit(0)
            else:
                print(f"[Launcher] UAC prompt failed with return code: {ret}")
        except Exception as e:
            print(f"[Launcher] Failed to elevate process: {e}")
            
        # If elevation failed or was denied, show error message
        # We can use ctypes to show a native Windows MessageBox before exiting
        ctypes.windll.user32.MessageBoxW(
            None,
            "이 프로그램은 물리적 드라이브 섹터에 직접 액세스하기 때문에 관리자 권한(Administrator)이 필요합니다.\n\n프로그램을 관리자 권한으로 실행해 주세요.",
            "관리자 권한 필요",
            0x10 | 0x0  # MB_ICONERROR | MB_OK
        )
        sys.exit(1)
    
    # Process is elevated, launch GUI
    print("[Launcher] Starting Recovery App...")
    from gui import RecoveryApp
    app = RecoveryApp()
    app.mainloop()

if __name__ == "__main__":
    main()
