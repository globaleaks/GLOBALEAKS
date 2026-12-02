export interface TriggerEntry {
  type: "step" | "fieldgroup" | "field";
  id: string;
  title: string;
  depth: number;
  fields: string[];
}

export interface TriggerLabel {
  label: string;
  path: string;
}

export interface TriggerItem extends TriggerEntry {
  label: string;
  path: string;
  disabled: boolean;
}
