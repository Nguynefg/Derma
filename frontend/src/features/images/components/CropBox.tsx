import { useRef, type KeyboardEvent, type PointerEvent } from 'react';
import type { Region } from '../types';

/** Máy chủ cần vùng cắt tối thiểu 224 px mỗi chiều; cộng 2 px để không hụt khi làm tròn. */
const MIN_PIXELS = 226;
const clamp = (value: number, min: number, max: number) => Math.min(Math.max(value, min), max);

type Corner = 'nw' | 'ne' | 'se' | 'sw';
type Action = 'move' | Corner;

/** Khung cắt kéo được ngay trên ảnh. Tọa độ tính theo phần trăm kích thước ảnh. */
export function CropBox({
  region,
  dimensions,
  disabled,
  onChange,
}: {
  region: Region;
  dimensions: { width: number; height: number };
  disabled: boolean;
  onChange: (next: Region) => void;
}) {
  const drag = useRef<{ action: Action; x: number; y: number; start: Region } | null>(null);
  const minWidth = Math.min(100, (MIN_PIXELS / dimensions.width) * 100);
  const minHeight = Math.min(100, (MIN_PIXELS / dimensions.height) * 100);

  const apply = (start: Region, action: Action, dx: number, dy: number) => {
    if (action === 'move') {
      onChange({
        ...start,
        x: clamp(start.x + dx, 0, 100 - start.width),
        y: clamp(start.y + dy, 0, 100 - start.height),
      });
      return;
    }
    let left = start.x,
      top = start.y,
      right = start.x + start.width,
      bottom = start.y + start.height;
    if (action.includes('w')) left = clamp(left + dx, 0, Math.max(0, right - minWidth));
    else right = clamp(right + dx, Math.min(100, left + minWidth), 100);
    if (action.includes('n')) top = clamp(top + dy, 0, Math.max(0, bottom - minHeight));
    else bottom = clamp(bottom + dy, Math.min(100, top + minHeight), 100);
    onChange({ x: left, y: top, width: right - left, height: bottom - top });
  };

  const begin = (action: Action) => (event: PointerEvent<HTMLElement>) => {
    if (disabled || event.button !== 0) return;
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { action, x: event.clientX, y: event.clientY, start: region };
  };
  const move = (event: PointerEvent<HTMLElement>) => {
    const frame = event.currentTarget.closest('.image-preview-frame')?.getBoundingClientRect();
    if (!drag.current || !frame) return;
    event.stopPropagation();
    const { action, x, y, start } = drag.current;
    apply(
      start,
      action,
      ((event.clientX - x) / frame.width) * 100,
      ((event.clientY - y) / frame.height) * 100,
    );
  };
  const end = () => {
    drag.current = null;
  };
  // Bàn phím: phím mũi tên di chuyển khung, giữ Shift để đổi cỡ từ góc dưới bên phải.
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const step = { ArrowLeft: [-2, 0], ArrowRight: [2, 0], ArrowUp: [0, -2], ArrowDown: [0, 2] }[
      event.key
    ];
    if (!step || disabled) return;
    event.preventDefault();
    apply(region, event.shiftKey ? 'se' : 'move', step[0], step[1]);
  };

  return (
    <div
      className={'crop-selection' + (disabled ? ' disabled' : '')}
      role="group"
      tabIndex={disabled ? -1 : 0}
      aria-label="Khung cắt ảnh. Phím mũi tên để di chuyển, giữ Shift và phím mũi tên để đổi cỡ."
      style={{
        left: region.x + '%',
        top: region.y + '%',
        width: region.width + '%',
        height: region.height + '%',
      }}
      onPointerDown={begin('move')}
      onPointerMove={move}
      onPointerUp={end}
      onPointerCancel={end}
      onKeyDown={onKeyDown}
    >
      {(['nw', 'ne', 'se', 'sw'] as const).map((corner) => (
        <i
          key={corner}
          aria-hidden="true"
          onPointerDown={begin(corner)}
          onPointerMove={move}
          onPointerUp={end}
          onPointerCancel={end}
        />
      ))}
    </div>
  );
}
