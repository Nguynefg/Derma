@echo off
rem Huấn luyện lại mô hình ảnh da trên GPU NVIDIA rồi đánh giá và đóng gói.
rem Không tự thay mô hình đang chạy trên web (backend\models\active).
chcp 65001 >nul
setlocal
cd /d "%~dp0..\.."
set "PY=.venv-research\Scripts\python.exe"
set "MANIFEST=research\artifacts\folder-audit-v1\manifest.csv"
set "RUN=research\artifacts\folder-run-v2"
set "PKG=research\artifacts\folder-package-v2"

if not exist "%PY%" (
  echo Không thấy môi trường .venv-research. Tạo bằng: py -3.12 -m venv .venv-research
  goto :fail
)
if not exist "%MANIFEST%" (
  echo Không thấy %MANIFEST%. Chạy research\prepare_folders.py trước.
  goto :fail
)

echo [1/4] Kiểm tra PyTorch có dùng được GPU không...
"%PY%" -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" 2>nul
if errorlevel 1 (
  echo     Chưa có PyTorch bản GPU. Đang cài torch 2.6 + CUDA 12.4, tải 2.5 GB, cần trống khoảng 8 GB ở ổ %~d0.
  rem Để tệp tạm của pip ở cùng ổ với dự án và không lưu bộ nhớ đệm, tránh đầy ổ C:.
  set "TMP=%CD%\.pip-tmp"
  set "TEMP=%CD%\.pip-tmp"
  if not exist ".pip-tmp" mkdir ".pip-tmp"
  "%PY%" -m pip cache purge >nul 2>&1
  "%PY%" -m pip install --no-cache-dir --upgrade --force-reinstall --no-deps torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
  if errorlevel 1 (
    rmdir /s /q ".pip-tmp" 2>nul
    echo     Cài không được. Nếu báo "No space left on device": dọn trống ổ %~d0 và ổ C:, rồi chạy lại.
    goto :fail
  )
  rmdir /s /q ".pip-tmp" 2>nul
  "%PY%" -m pip install --no-cache-dir "pandas>=2.2,<3" "scikit-learn>=1.6,<2" "pillow>=11,<13"
)
"%PY%" -c "import torch; print('    GPU:', torch.cuda.get_device_name(0), '| torch', torch.__version__)"
if errorlevel 1 goto :fail

if exist "%RUN%\best.pt" (
  echo [2/4] Đã có %RUN%\best.pt, bỏ qua bước huấn luyện. Xóa thư mục này nếu muốn train lại.
) else (
  echo [2/4] Huấn luyện, khoảng 30-60 phút. Đừng tắt cửa sổ này.
  "%PY%" research\legacy\train_v2.py --manifest "%MANIFEST%" --out "%RUN%"
  if errorlevel 1 goto :fail
)

if exist "%PKG%\model-card.json" (
  echo [3/4] Đã có gói %PKG%, bỏ qua bước đóng gói.
) else (
  echo [3/4] Đánh giá trên tập test và đóng gói...
  "%PY%" research\package_model.py --manifest "%MANIFEST%" --checkpoint "%RUN%\best.pt" --mapping research\folder-label-map.json --image-type clinical --version folder-groups-v2 --output "%PKG%" --reviewed-for-research --reviewed-by "Automated technical evaluation; no clinician review"
  if errorlevel 1 goto :fail
)

echo [4/4] So sánh với mô hình đang dùng trên web:
"%PY%" -c "import json;o=json.load(open(r'backend\models\active\evaluation.json'));n=json.load(open(r'%PKG%\evaluation.json'));f=lambda e:(e['classification_report']['accuracy'],e['balanced_accuracy'],e['macro_f1'],e['test_selective_metrics']['coverage'],e['test_selective_metrics']['accuracy_on_accepted']);a,b=f(o),f(n);[print(f'    {t:<28}{x:>8.1%%}  ->{y:>8.1%%}') for t,x,y in zip(['Do chinh xac','Do chinh xac can bang','Macro-F1','Ty le anh duoc tra loi','Dung trong so da tra loi'],a,b)]"
echo.
echo Xong. Xem bảng so sánh ở trên để quyết định có thay mô hình trên web không.
pause
exit /b 0

:fail
echo.
echo Có lỗi, xem thông báo phía trên.
pause
exit /b 1
