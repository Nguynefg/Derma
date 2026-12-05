import { useEffect, useRef, useState } from 'react';
import { api, setCsrf } from '../../../shared/api/api';
import type { User } from '../../../shared/types';

type IdentityService = {
  initialize: (config: {
    client_id: string;
    nonce: string;
    auto_select: boolean;
    callback: (result: { credential: string }) => void;
  }) => void;
  renderButton: (element: HTMLElement, config: Record<string, string | number>) => void;
};
declare global {
  interface Window {
    google?: { accounts: { id: IdentityService } };
  }
}
let loader: Promise<void> | undefined;
function loadGoogle() {
  if (window.google?.accounts.id) return Promise.resolve();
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
  const container = useRef<HTMLDivElement>(null);
  const callbacks = useRef({ onSuccess, onError });
  callbacks.current = { onSuccess, onError };
  const [available, setAvailable] = useState(false);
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
        if (!active || !container.current || !window.google) return;
        window.google.accounts.id.initialize({
          client_id: google.client_id,
          nonce: google.nonce,
          auto_select: false,
          callback: async ({ credential }) => {
            if (!active) return;
            setBusy(true);
            try {
              const result = await api<{ user: User; csrf: string }>('/auth/google', {
                method: 'POST',
                body: JSON.stringify({ credential }),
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
        });
        window.google.accounts.id.renderButton(container.current, {
          theme: 'outline',
          size: 'large',
          text: 'continue_with',
          shape: 'rectangular',
          locale: 'vi',
          width: Math.min(360, window.innerWidth - 96),
        });
        setAvailable(true);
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
  return (
    <div className="google-signin" aria-busy={busy}>
      <div ref={container} style={busy ? { pointerEvents: 'none', opacity: 0.6 } : undefined} />
      {busy && <small role="status">Đang đăng nhập…</small>}
      {available && (
        <div className="auth-divider">
          <span>hoặc dùng email</span>
        </div>
      )}
    </div>
  );
}
