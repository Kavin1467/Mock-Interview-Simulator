import React from 'react';
import { AlertCircle, CheckCircle2, X } from 'lucide-react';

interface BannerProps {
  variant: 'error' | 'success' | 'warning';
  message: string;
  onDismiss?: () => void;
}

export const Banner: React.FC<BannerProps> = ({ variant, message, onDismiss }) => {
  const styles =
    variant === 'error'
      ? 'border-rose-500/30 bg-rose-500/10 text-rose-200'
      : variant === 'warning'
        ? 'border-amber-500/30 bg-amber-500/10 text-amber-200'
        : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200';

  const Icon = variant === 'success' ? CheckCircle2 : AlertCircle;

  return (
    <div className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs ${styles}`}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <p className="flex-1 leading-relaxed">{message}</p>
      {onDismiss && (
        <button type="button" onClick={onDismiss} className="opacity-70 hover:opacity-100">
          <X className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
};
