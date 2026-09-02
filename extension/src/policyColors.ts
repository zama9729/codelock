export interface PolicyColor {
  border: string;
  bg: string;
}

export const POLICY_PALETTE: PolicyColor[] = [
  { border: "#4A90D9", bg: "color-mix(in srgb, #4A90D9 20%, transparent)" },
  { border: "#E67E22", bg: "color-mix(in srgb, #E67E22 20%, transparent)" },
  { border: "#9B59B6", bg: "color-mix(in srgb, #9B59B6 20%, transparent)" },
  { border: "#27AE60", bg: "color-mix(in srgb, #27AE60 20%, transparent)" },
  { border: "#E74C3C", bg: "color-mix(in srgb, #E74C3C 18%, transparent)" },
  { border: "#16A085", bg: "color-mix(in srgb, #16A085 20%, transparent)" },
  { border: "#F39C12", bg: "color-mix(in srgb, #F39C12 22%, transparent)" },
  { border: "#8E44AD", bg: "color-mix(in srgb, #8E44AD 20%, transparent)" },
  { border: "#2980B9", bg: "color-mix(in srgb, #2980B9 20%, transparent)" },
  { border: "#C0392B", bg: "color-mix(in srgb, #C0392B 18%, transparent)" },
];

export function syntheticPolicyId(path: string, mode: string): string {
  return `direct:${path}:${mode}`;
}

export function colorForPolicyId(policyId: string): PolicyColor {
  let hash = 0;
  for (let i = 0; i < policyId.length; i++) {
    hash = (hash * 31 + policyId.charCodeAt(i)) >>> 0;
  }
  return POLICY_PALETTE[hash % POLICY_PALETTE.length];
}
