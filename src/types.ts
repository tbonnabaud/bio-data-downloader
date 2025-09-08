export interface DataType {
  id: string;
  name: string;
  sources: string[]; // IDs of DataSource
}

export interface DataSource {
  id: string;
  name: string;
}