# USB RAW Data Recovery Professional (USB RAW 데이터 복구 프로페셔널)

A professional, low-level (direct-sector) data recovery solution for Windows, designed to recover data from exFAT USB drives showing RAW format or other file system corruption. It can reconstruct the original folder structure or carve files directly from raw sectors.

RAW 포맷으로 인식 오류가 발생하거나 파일 시스템이 손상된 exFAT USB 드라이브의 데이터를 원본 폴더 구조 그대로 또는 로우레벨 파일 카빙 방식으로 복구할 수 있는 Windows 전용 데이터 복구 프로그램입니다.

---

## 🌐 English Version

### 🌟 Key Features

#### 1. Fast File System Recovery
* **Auto-Boundary Correction**: Detects the true partition boundary (`dwDataRegionOffset`) of corrupted exFAT partitions using a sector-level search for root directory entry signatures (`\x83`, `\x81`, `\x82`).
* **In-Memory VBR Spoofing & Checksum Correction**: Dynamically patches the Boot Record in memory and recalculates the exFAT VBR checksum to pass mounting validations.
* **Directory Tree Reconstruction**: Recursively traverses directory tables and clones files to the destination with original paths and names intact.

#### 2. Deep File Carving
* **Physical Sector Scanning**: Scans raw bytes when metadata is completely lost.
* **Signature Detection**: Supports JPG, PNG, GIF, PDF, ZIP, HWP, OLE2, MKV, MP4, WAV, AVI, and MP3.
* **Office/Hwp Sub-container Classifier**: Automatically inspects ZIP/OLE2 containers and updates file extensions to **XLSX, PPTX, DOCX, HWPX, XLS, PPT, DOC, and HWP** by parsing internal directory trees and headers.

#### 3. Responsive Dark-Themed GUI
* **UAC Auto-Elevation**: Prompts for required administrator privileges automatically.
* **Real-Time Progress Metrics**: Shows overall device scan progress and current file copying speeds.
* **Interactive Console Log**: Logs scanning steps and errors in real-time.

---

### 📂 Project Structure

```
DiskReco/
│
├── main.py                # Entry point (handles administrator elevation and UI launch)
├── gui.py                 # Tkinter-based dark-themed GUI dashboard & async workers
├── recovery_engine.py     # Raw I/O stream, partition scanning, VBR patcher, and directory walker
├── carver.py              # Signature carver and sub-type document classifier
└── .gitignore             # Git ignore patterns for virtual environments and recovery directories
```

---

### ⚡ Installation & Setup

#### 1. Python Environment & Dependencies
This application is designed specifically for Windows OS to perform low-level direct raw drive operations. Python 3.8+ is recommended.

```bash
# FATtools is required for filesystem structure parsing
pip install FATtools
```

#### 2. Administrator Privileges
Running the tool requires **Administrator privileges** to gain read access to raw physical drive paths (e.g. `\\.\PhysicalDriveX` or `\\.\X:`). `main.py` automatically detects and prompts for elevation via UAC.

---

### 🚀 Usage Instructions

1. **Launch the Application**:
   ```bash
   python main.py
   ```
2. **Select the Source Drive**:
   * Choose the target RAW USB drive from the dropdown list. If not visible, click **Scan Drives**.
3. **Choose Recovery Mode**:
   * `Fast File System Recovery`: Attempts to restore the original folder structure, filenames, and paths.
   * `Deep File Carving`: Extracts files sequentially from raw sectors using headers/footers when the file system structure is unrecoverable.
4. **Choose Destination Folder**:
   * Select a path on another drive to copy the recovered files. (Do not save files directly back onto the source recovery drive).
5. **Start Recovery**:
   * Click **Start Data Recovery** to begin. Monitor progress using the progress bars and logs.

---

## 🇰🇷 한국어 버전 (Korean Version)

### 🌟 주요 기능

#### 1. 빠른 파일 시스템 복구 (Fast File System Recovery)
* **오토 파티션 경계 탐색 (Auto-Boundary Correction)**: exFAT VBR의 `dwDataRegionOffset` 필드나 파티션 테이블이 깨져 RAW 상태로 인식될 때, 디스크 세그먼트 스캔을 통해 root directory entry의 특수 시그니처(`\x83`, `\x81`, `\x82`)를 자동 감지하고 올바른 파티션 경계를 재구성합니다.
* **메모리 VBR 스푸핑 및 체크섬 보정**: 감지된 정상 오프셋 파라미터를 VBR 바이트 스트림에 실시간 주입하고 exFATChecksum을 재산출하여 보정합니다. 이를 통해 깨진 파일 시스템 마운트를 성공적으로 유도합니다.
* **폴더 트리 및 파일명 복원**: 메모리에 마운트된 볼륨의 디렉토리 테이블 구조를 재귀 탐색하여 원본 파일 경로, 파일 이름, 확장자를 보존한 상태로 대상 드라이브에 안전하게 복사합니다.

#### 2. 정밀 시그니처 카빙 (Deep File Carver)
* **물리 섹터 직접 검색**: 파일 시스템 메타데이터 영역까지 완전히 파괴된 최악의 시나리오에서도 물리 섹터 데이터 스트림을 순차 스캔하여 복구를 수행합니다.
* **다양한 파일 포맷 헤더/푸터 탐색**: JPG, PNG, GIF, PDF, ZIP, HWP, OLE2, MKV, MP4, WAV, AVI, MP3 복구 지원.
* **지능형 서브 파일 분류 엔진 (Sub-container Classifier)**:
  * 카빙 중 발견된 generic ZIP 파일에 대해 내부 구조(`xl/workbook`, `ppt/presentation`, `word/document`, `hwpml` 등)를 검사하여 **XLSX, PPTX, DOCX, HWPX**로 확장자를 자동 변경 및 분류합니다.
  * OLE2 구조 문서에 대해 내부 스트림 테이블(`WordDocument`, `Workbook`, `FileHeader`)을 식별하여 **XLS, PPT, DOC, HWP** 파일로 자동 복원합니다.

#### 3. 직관적인 다크 테마 GUI 대시보드
* **UAC 관리자 권한 자동 승격**: 디바이스 직접 리딩을 위한 드라이브 세그먼트 입출력(Raw I/O)에는 관리자 권한이 요구되므로, 실행 시 UAC 창을 통해 편리하게 관리자 권한을 취득합니다.
* **실시간 복구 프로그레스 인디케이터**: 디바이스 카빙 탐색률 및 개별 파일 전송 현황을 시각화합니다.
* **인터랙티브 콘솔 로그**: 스캔 상태와 오류 사항을 실시간으로 로깅 창에 출력합니다.

---

### 📂 프로젝트 구조

```
DiskReco/
│
├── main.py                # 프로그램 진입점 (UAC 권한 체크 및 GUI 론처)
├── gui.py                 # Tkinter 기반 다크 모드 GUI & 비동기 작업 관리
├── recovery_engine.py     # 로우레벨 디스크 Raw I/O 스트림 정의 및 파티션 보정 알고리즘
├── carver.py              # 파일 시그니처 분석 및 하부 문서 분류 가동 카빙 엔진
└── .gitignore             # 가상 환경 및 복구 결과물 원격 저장 방지 설정
```

---

### ⚡ 설치 및 준비 사항

#### 1. 파이썬 환경 및 의존성 라이브러리 설치
본 프로그램은 물리 디바이스 드라이브 입출력을 다루며 Windows 환경 전용으로 설계되었습니다. 파이썬 3.8 이상 버전을 권장합니다.

```bash
# 디스크 볼륨 구조체 탐색에 필수적인 FATtools 패키지 설치
pip install FATtools
```

#### 2. 관리자 권한 실행
물리 드라이브 디바이스 영역에 읽기 권한을 가지려면 반드시 **관리자 권한**으로 실행해야 합니다. `main.py`는 이를 자동으로 검사하여 UAC 프롬프트를 실행해 줍니다.

---

### 🚀 사용 방법

1. **프로그램 실행**:
   ```bash
   python main.py
   ```
2. **원본 드라이브 선택**:
   * 상단의 드라이브 선택 콤보박스에서 복구 대상인 RAW/Unknown 파일 시스템의 USB 드라이브를 선택합니다. (인식되지 않는 경우 `Scan Drives` 버튼 클릭)
3. **복구 옵션 설정**:
   * `Fast File System Recovery`: 파일 경로와 원본 폴더 이름 구조를 그대로 살리고 싶을 때 선택합니다.
   * `Deep File Carving`: 파일 시스템 레이아웃 손상이 매우 심해 폴더 복구가 작동하지 않거나, 파일 조각 카빙이 필요할 때 선택합니다.
4. **저장할 폴더 지정**:
   * 복구된 파일들을 안전하게 저장할 다른 드라이브의 대상 디렉토리를 `Browse...`를 통해 지정합니다. (※ 원본 드라이브와 같은 드라이브를 지정하지 않도록 주의해 주세요.)
5. **복구 시작**:
   * `Start Data Recovery`를 누르면 하단 진행 표시줄과 로그 창에 실시간 정보가 반영되며 작업이 수행됩니다.
