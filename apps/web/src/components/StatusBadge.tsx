import type { Lang } from "../types";
import { statusIcon, statusLabel } from "../i18n/messages";

interface StatusBadgeProps {
  lang: Lang;
  status: string;
}

/** Always pairs icon + localized text + semantic color for accessibility. */
export function StatusBadge({ lang, status }: StatusBadgeProps) {
  return (
    <span className={`badge badge-${status.toLowerCase()}`} data-status={status}>
      <span aria-hidden="true">{statusIcon(status)}</span>{" "}
      <span>{statusLabel(lang, status)}</span>
    </span>
  );
}
