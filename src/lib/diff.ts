// 원문과 익명화본의 어절(공백 단위) 비교.
// PRISM 모델은 고친 본문만 출력하므로, 바뀐 구간은 이 비교로 계산합니다.

export type SegKind = "same" | "del" | "ins";
export interface Seg {
  kind: SegKind;
  text: string;
}

function tokenize(s: string): string[] {
  // 공백을 앞 어절에 붙여서 보존 → 이어 붙이면 원문이 그대로 복원됨
  return s.match(/\S+\s*|\s+/g) ?? [];
}

export function diffWords(a: string, b: string): Seg[] {
  const x = tokenize(a);
  const y = tokenize(b);
  const norm = (t: string) => t.trim();
  const n = x.length;
  const m = y.length;

  // LCS 테이블 (블로그 한 편 수준 길이 가정)
  const dp: number[][] = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      dp[i][j] = norm(x[i]) === norm(y[j]) ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }

  const out: Seg[] = [];
  const push = (kind: SegKind, text: string) => {
    const last = out[out.length - 1];
    if (last && last.kind === kind) last.text += text;
    else out.push({ kind, text });
  };

  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (norm(x[i]) === norm(y[j])) {
      push("same", y[j]);
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      push("del", x[i++]);
    } else {
      push("ins", y[j++]);
    }
  }
  while (i < n) push("del", x[i++]);
  while (j < m) push("ins", y[j++]);
  return out;
}

export function countChanges(segs: Seg[]): number {
  // 연속된 del/ins 묶음을 한 구간으로 셈
  let count = 0;
  let inChange = false;
  for (const s of segs) {
    if (s.kind === "same") inChange = false;
    else if (!inChange) {
      count++;
      inChange = true;
    }
  }
  return count;
}
