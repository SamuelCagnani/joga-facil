import { cn } from '../lib/cn';
import { initials } from '../lib/format';

const sizes = {
  sm: 'h-8 w-8 text-xs',
  md: 'h-10 w-10 text-sm',
  lg: 'h-14 w-14 text-lg',
};

interface UserAvatarProps {
  name: string;
  size?: keyof typeof sizes;
  className?: string;
}

export function UserAvatar({ name, size = 'md', className }: UserAvatarProps) {
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center justify-center rounded-full border border-emerald-300/20 bg-gradient-to-br from-emerald-400/25 to-teal-500/10 font-bold text-emerald-200',
        sizes[size],
        className,
      )}
      aria-hidden="true"
    >
      {initials(name)}
    </span>
  );
}
