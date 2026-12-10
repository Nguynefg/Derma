@echo off
rem Huấn luyện ConvNeXt-Tiny (mạnh hơn ResNet-18) trên GPU, đánh giá và đóng gói.
rem Không tự thay mô hình đang chạy trên web (backend\models\active).
chcp 65001 >nul
setlocal
cd /d "%~dp0.."
set "PY=.venv-research\Scripts\python.exe"
set "MANIFEST=research\artifacts\folder-audit-v1\manifest.csv"
set "RUN=research\artifacts\folder-run-v3"
set "PKG=research\artifacts\folder-package-v3"

"%PY%" -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" 2>nul
if errorlevel 1 (
  echo Chưa có PyTorch bản GPU. Chạy scripts\archive\train-gpu.cmd một lần trước.
  goto :fail
)

if exist "%RUN%\best.pt" (
  echo [1/3] Đã có %RUN%\best.pt, bỏ qua huấn luyện. Xóa thư mục này nếu muốn train lại.
) else (
  echo [1/3] Huấn luyện ConvNeXt-Tiny, khoảng 1,5-2,5 giờ. Cắm sạc, tắt game, đừng tắt cửa sổ này.
  "%PY%" research\train_v3.py --manifest "%MANIFEST%" --out "%RUN%" --arch convnext_tiny --size 224
  if errorlevel 1 (
    if exist "%RUN%\best.pt" echo Đã lưu mô hình tốt nhất trước khi lỗi; chạy lại file này để đóng gói bản đó.
    goto :fail
  )
)

if exist "%PKG%\model-card.json" (
  echo [2/3] Đã có gói %PKG%, bỏ qua đóng gói.
) else (
  echo [2/3] Đánh giá trên tập test và đóng gói...
  "%PY%" research\package_model.py --manifest "%MANIFEST%" --checkpoint "%RUN%\best.pt" --mapping research\folder-label-map.json --image-type clinical --version folder-groups-v3 --output "%PKG%" --reviewed-for-research --reviewed-by "Automated technical evaluation; no clinician review"
  if errorlevel 1 goto :fail
)

echo [3/3] So sánh ResNet-18 (v2) với ConvNeXt-Tiny (v3) trên tập test:
"%PY%" -c "import json;o=json.load(open(r'research\artifacts\folder-package-v2\evaluation.json'));n=json.load(open(r'%PKG%\evaluation.json'));f=lambda e:(e['classification_report']['accuracy'],e['balanced_accuracy'],e['macro_f1'],e['test_selective_metrics']['coverage'],e['test_selective_metrics']['accuracy_on_accepted']);a,b=f(o),f(n);[print(f'    {t:<28}{x:>8.1%%}  ->{y:>8.1%%}') for t,x,y in zip(['Do chinh xac','Do chinh xac can bang','Macro-F1','Ty le anh duoc tra loi','Dung trong so da tra loi'],a,b)]"
echo.
echo Xong. Xem bảng so sánh ở trên.
pause
exit /b 0

:fail
echo.
echo Có lỗi, xem thông báo phía trên.
pause
exit /b 1
