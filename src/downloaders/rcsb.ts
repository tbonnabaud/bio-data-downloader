import JSZip from "jszip";
import pako from "pako";

async function downloadPdbFromRCSB(name: string, outputZip: JSZip) {
  const filename = `${name}.pdb`;
  const url = `https://files.rcsb.org/download/${filename}.gz`;

  const response = await fetch(url);
  if (response.ok) {
    const arrayBuffer = await response.arrayBuffer();
    const data = pako.ungzip(arrayBuffer);
    outputZip.file(filename, data);
  } else {
    throw new Error(`${response.status} - ${url}`);
  }
}

export async function downloadAllPdbFromRCSB(
  nameList: string[]
): Promise<JSZip> {
  const outputZip = new JSZip();
  const batchSize = 100;

  for (let i = 0; i < nameList.length; i += batchSize) {
    const batch = nameList.slice(i, i + batchSize);
    await Promise.all(
      batch.map((name) => downloadPdbFromRCSB(name, outputZip))
    );
  }

  return outputZip;
}
