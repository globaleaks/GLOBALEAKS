// Font Awesome takes the MutationObserver of the window once, as its module is loaded,
// and converts the icons below the target of every record of added nodes. The icons are
// marked as converted only later, in an animation frame: the records of one batch with
// the same target, as the rows a @for inserts one by one in their container, each collect
// again every icon below it. Twenty rows of seven icons were converted, and sanitized,
// 8820 times instead of 140.
//
// While its module is loaded Font Awesome is given an observer that hands it, of the
// records it would convert from, only those whose target is neither the target of another
// one nor below it: what the others would convert is converted by these. Every other
// record reaches it unchanged.

const NativeMutationObserver = window.MutationObserver;

function isConverted(node: Node | undefined): boolean {
  return node instanceof Element && node.hasAttribute("data-fa-i2svg");
}

function convertsFrom(record: MutationRecord): boolean {
  return record.type === "childList" && record.addedNodes.length > 0 && !isConverted(record.addedNodes[0]);
}

function dedupe(records: MutationRecord[]): MutationRecord[] {
  const targets = new Set<Node>();
  for (const record of records) {
    if (convertsFrom(record)) {
      targets.add(record.target);
    }
  }

  const kept = new Set<Node>();
  return records.filter((record) => {
    if (!convertsFrom(record)) {
      return true;
    }

    if (kept.has(record.target)) {
      return false;
    }

    for (let node = record.target.parentNode; node; node = node.parentNode) {
      if (targets.has(node)) {
        return false;
      }
    }

    kept.add(record.target);
    return true;
  });
}

class IconsMutationObserver extends NativeMutationObserver {
  constructor(callback: MutationCallback) {
    super((records, observer) => callback(dedupe(records), observer));
  }
}

window.MutationObserver = IconsMutationObserver;

export function restoreMutationObserver(): void {
  window.MutationObserver = NativeMutationObserver;
}
