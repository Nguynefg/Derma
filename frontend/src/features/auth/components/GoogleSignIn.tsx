import { useEffect, useRef, useState } from 'react';
import { api, setCsrf } from '../../../shared/api/api';
import type { User } from '../../../shared/types';

type TokenClient = { requestAccessToken: () => void };
type OAuthService = {
  initTokenClient: (config: {
    client_id: string;
    scope: string;
    prompt: string;
    state: string;
    callback: (result: { access_token?: string; state?: string; error?: string }) => void;
    error_callback: (error: { type: string }) => void;
  }) => TokenClient;
};
declare global {
  interface Window {
    google?: { accounts: { oauth2: OAuthService } };
  }
}
let loader: Promise<void> | undefined;
function loadGoogle() {
  if (window.google?.accounts.oauth2) return Promise.resolve();
  if (!loader)
    loader = new Promise<void>((resolve, reject) => {
      const script = document.createElement('script');
      const timer = window.setTimeout(() => {
        script.remove();
        loader = undefined;
        reject(new Error('Chưa tải được đăng nhập Google. Bạn có thể đăng nhập bằng email.'));
      }, 15000);
      script.src = 'https://accounts.google.com/gsi/client';
      script.async = true;
      script.onload = () => {
        window.clearTimeout(timer);
        resolve();
      };
      script.onerror = () => {
        window.clearTimeout(timer);
        script.remove();
        loader = undefined;
        reject(new Error('Không tải được đăng nhập Google. Bạn có thể dùng email.'));
      };
      document.head.appendChild(script);
    });
  return loader;
}

export function GoogleSignIn({
  onSuccess,
  onError,
}: {
  onSuccess: (user: User) => void;
  onError: (message: string) => void;
}) {
  const callbacks = useRef({ onSuccess, onError });
  callbacks.current = { onSuccess, onError };
  const [client, setClient] = useState<TokenClient | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    api<{ google: { client_id: string; nonce: string } | null }>('/auth/providers', {
      signal: controller.signal,
    })
      .then(async ({ google }) => {
        if (!google || !active) return;
        await loadGoogle();
        if (!active || !window.google) return;
        const tokenClient = window.google.accounts.oauth2.initTokenClient({
          client_id: google.client_id,
          scope: 'openid email profile',
          prompt: 'select_account',
          state: google.nonce,
          callback: async ({ access_token, state, error }) => {
            if (!active) return;
            if (!access_token || error) {
              // Người dùng bấm Hủy ở cửa sổ Google thì thôi, không báo lỗi.
              if (error !== 'access_denied')
                callbacks.current.onError('Google chưa cho đăng nhập. Vui lòng thử lại.');
              return;
            }
            setBusy(true);
            try {
              const result = await api<{ user: User; csrf: string }>('/auth/google', {
                method: 'POST',
                body: JSON.stringify({ access_token, state }),
                signal: controller.signal,
              });
              if (!active) return;
              setCsrf(result.csrf);
              callbacks.current.onSuccess(result.user);
            } catch (error) {
              if (active) callbacks.current.onError((error as Error).message);
            } finally {
              if (active) setBusy(false);
            }
          },
          error_callback: ({ type }) => {
            if (active && type === 'popup_failed_to_open')
              callbacks.current.onError(
                'Trình duyệt đang chặn cửa sổ Google. Hãy cho phép cửa sổ bật lên rồi thử lại.',
              );
          },
        });
        setClient(tokenClient);
      })
      .catch((error) => {
        if (active && !controller.signal.aborted)
          callbacks.current.onError((error as Error).message);
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, []);
  if (!client) return null;
  return (
    <div className="google-signin">
      <button
        type="button"
        className="button secondary full"
        disabled={busy}
        aria-busy={busy}
        onClick={() => client.requestAccessToken()}
      >
        <svg viewBox="0 0 48 48" width="20" height="20" aria-hidden="true">
          <path
            fill="#EA4335"
            d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"
          />
          <path
            fill="#4285F4"
            d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"
          />
          <path
            fill="#FBBC05"
            d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"
          />
          <path
            fill="#34A853"
            d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"
          />
        </svg>
        {busy ? 'Đang đăng nhập…' : 'Đăng nhập bằng Google'}
      </button>
      <div className="auth-divider">
        <span>hoặc dùng email</span>
      </div>
    </div>
  );
}
