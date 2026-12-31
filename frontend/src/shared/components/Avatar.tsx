import { useState } from 'react';
import type { User } from '../types/index';

/** Ảnh đại diện; chưa có ảnh hoặc ảnh lỗi thì hiện chữ cái đầu của tên. */
export function Avatar({ user }: { user: User }) {
  const [failed, setFailed] = useState('');
  return (
    <span className="avatar" aria-hidden="true">
      {user.avatar && failed !== user.avatar ? (
        <img src={user.avatar} alt="" onError={() => setFailed(user.avatar!)} />
      ) : (
        user.name.charAt(0).toUpperCase()
      )}
    </span>
  );
}
