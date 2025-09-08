import type { DataSource, DataType } from "./types";

export const DATA_TYPES: DataType[] = [
  { id: "pdb", name: "Protein Data Bank", sources: ["alphafold", "rcsb"] },
  // { id: "dummy", name: "Dummy", sources: [] },
];

export const DATA_SOURCES: DataSource[] = [
  { id: "alphafold", name: "Alphafold" },
  { id: "rcsb", name: "RCSB" },
];
