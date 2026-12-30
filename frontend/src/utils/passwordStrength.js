/**
 * Client-side password complexity evaluator mirroring backend policy.
 */
export function evaluatePasswordStrength(password = '') {
  const checks = {
    length: password.length >= 8,
    uppercase: /[A-Z]/.test(password),
    lowercase: /[a-z]/.test(password),
    number: /\d/.test(password),
    special: /[^A-Za-z0-9]/.test(password),
  };

  const score = Object.values(checks).filter(Boolean).length;

  let label = 'Too weak';
  let colorClass = 'bg-error';
  let textClass = 'text-error';

  if (score === 5) {
    label = 'Strong';
    colorClass = 'bg-emerald-500';
    textClass = 'text-emerald-600 dark:text-emerald-400';
  } else if (score === 4) {
    label = 'Good';
    colorClass = 'bg-primary';
    textClass = 'text-primary';
  } else if (score === 3) {
    label = 'Fair';
    colorClass = 'bg-amber-500';
    textClass = 'text-amber-600 dark:text-amber-400';
  } else if (score >= 1) {
    label = 'Weak';
    colorClass = 'bg-error';
    textClass = 'text-error';
  }

  return {
    checks,
    score,
    maxScore: 5,
    isStrong: score === 5,
    label,
    colorClass,
    textClass,
  };
}
