'use client';

import React, { useEffect, useRef, useState, useCallback } from 'react';
import Script from 'next/script';
import { cognifyApi } from '@/lib/api';

interface GoogleSignInButtonProps {
  onSuccess: (idToken: string) => void;
  onError?: (message: string) => void;
  text?: 'signin_with' | 'signup_with' | 'continue_with';
}

interface GoogleAccountsIdInitializeConfig {
  client_id: string;
  callback: (response: { credential?: string }) => void;
  ux_mode?: 'popup' | 'redirect';
}

interface GoogleAccountsIdRenderOptions {
  theme?: 'outline' | 'filled_blue' | 'filled_black';
  size?: 'large' | 'medium' | 'small';
  width?: string | number;
  text?: 'signin_with' | 'signup_with' | 'continue_with' | 'signin';
  shape?: 'rectangular' | 'pill' | 'circle' | 'square';
}

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: GoogleAccountsIdInitializeConfig) => void;
          renderButton: (element: HTMLElement, options: GoogleAccountsIdRenderOptions) => void;
        };
      };
    };
  }
}

export function GoogleSignInButton({
  onSuccess,
  onError,
  text = 'continue_with',
}: GoogleSignInButtonProps) {
  const buttonRef = useRef<HTMLDivElement>(null);
  const envClientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID?.trim() || null;
  const [clientId, setClientId] = useState<string | null>(envClientId);
  const [checkingConfig, setCheckingConfig] = useState<boolean>(!envClientId);
  const [scriptLoaded, setScriptLoaded] = useState<boolean>(false);

  useEffect(() => {
    if (envClientId) {
      return;
    }

    let cancelled = false;
    cognifyApi
      .getGoogleConfig()
      .then((cfg) => {
        if (!cancelled) {
          setClientId(cfg.enabled && cfg.client_id ? cfg.client_id : null);
        }
      })
      .finally(() => {
        if (!cancelled) setCheckingConfig(false);
      });

    return () => {
      cancelled = true;
    };
  }, [envClientId]);

  const initGoogle = useCallback(() => {
    if (!clientId || !window.google || !buttonRef.current) return;
    try {
      buttonRef.current.innerHTML = '';
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: (response: { credential?: string }) => {
          if (response?.credential) {
            onSuccess(response.credential);
          } else {
            onError?.('Google Sign-In was cancelled or did not return an ID token.');
          }
        },
        ux_mode: 'popup',
      });
      window.google.accounts.id.renderButton(buttonRef.current, {
        theme: 'outline',
        size: 'large',
        width: '100%',
        text,
        shape: 'rectangular',
      });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to initialize Google Sign-In.';
      onError?.(msg);
    }
  }, [clientId, onSuccess, onError, text]);

  useEffect(() => {
    if (clientId && (scriptLoaded || window.google)) {
      initGoogle();
    }
  }, [clientId, scriptLoaded, initGoogle]);

  if (checkingConfig) {
    return (
      <div className="w-full h-[40px] rounded-lg border border-slate-200 bg-slate-50 animate-pulse" />
    );
  }

  if (!clientId) {
    return (
      <div className="w-full rounded-xl border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-left text-xs text-amber-900 space-y-1">
        <p className="font-semibold">Google Sign-In requires OAuth Client ID configuration</p>
        <p className="text-[11px] text-amber-800 leading-relaxed">
          Set <code className="font-mono bg-amber-100 px-1 rounded">NEXT_PUBLIC_GOOGLE_CLIENT_ID</code> in{' '}
          <code className="font-mono bg-amber-100 px-1 rounded">.env.local</code> and{' '}
          <code className="font-mono bg-amber-100 px-1 rounded">GOOGLE_CLIENT_ID</code> in{' '}
          <code className="font-mono bg-amber-100 px-1 rounded">backend/.env</code>.
        </p>
      </div>
    );
  }

  return (
    <>
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onLoad={() => setScriptLoaded(true)}
        onError={() =>
          onError?.('Failed to load Google Sign-In script. Check your network connection.')
        }
      />
      <div ref={buttonRef} className="w-full flex justify-center min-h-[40px]" />
    </>
  );
}
