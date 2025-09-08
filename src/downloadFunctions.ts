import JSZip from "jszip";
import { downloadAllPdbFromRCSB } from "./downloaders/rcsb";
import { downloadAllPdbFromAlphafold } from "./downloaders/alphafold";

type Downloader = (nameList: string[]) => Promise<JSZip>;

/* This code snippet is defining a nested object named `DOWNLOAD_FUNCTIONS` that stores downloader
functions based on data type and data source identifiers. */
const DOWNLOAD_FUNCTIONS: Record<string, Record<string, Downloader>> = {
  pdb: {
    alphafold: downloadAllPdbFromAlphafold,
    rcsb: downloadAllPdbFromRCSB,
  },
};

/**
 * The function `getDownloadFunction` retrieves a downloader based on the provided data type and data
 * source identifiers.
 * @param {string} dataTypeId - The `dataTypeId` parameter represents the type of data for which you
 * want to download a file. It is a string that identifies the specific type of data.
 * @param {string} dataSourceId - The `dataSourceId` parameter is a string that represents the unique
 * identifier of the data source from which you want to download data.
 * @returns The function `getDownloadFunction` returns a `Downloader` function based on the
 * `dataTypeId` and `dataSourceId` provided as arguments.
 */
export function getDownloadFunction(
  dataTypeId: string,
  dataSourceId: string
): Downloader {
  if (!Object.hasOwn(DOWNLOAD_FUNCTIONS, dataTypeId))
    throw new Error("Invalid data type");
  if (!Object.hasOwn(DOWNLOAD_FUNCTIONS[dataTypeId], dataSourceId))
    throw new Error("Invalid data source");

  return DOWNLOAD_FUNCTIONS[dataTypeId][dataSourceId];
}
