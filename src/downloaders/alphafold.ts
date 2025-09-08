import JSZip from "jszip";

async function getPredictionPdbUrl(id: string): Promise<string> {
  const url = `https://alphafold.ebi.ac.uk/api/prediction/${id}`;
  const response = await fetch(url);

  if (response.ok) {
    const data = await response.json();
    return data[0].pdbUrl;
  } else {
    throw new Error(`${response.status} - ${url}`);
  }
}

async function searchProtein(id: string): Promise<{
  isReviewed: boolean;
  uniprotAccession: string;
  globalMetricValue: number;
  sequenceLength: number;
}> {
  const url = `https://alphafold.ebi.ac.uk/api/search?q=(text%3A*${id}%20OR%20text%3A${id}*)&type=main&start=0&rows=1`;
  const response = await fetch(url);

  if (response.ok) {
    const data = await response.json();
    const doc = data.docs[0];
    return {
      isReviewed: doc.isReviewed,
      uniprotAccession: doc.uniprotAccession,
      globalMetricValue: doc.globalMetricValue,
      sequenceLength: doc.uniprotEnd - doc.uniprotStart + 1,
    };
  } else {
    throw new Error(`${response.status} - ${url}`);
  }
}

async function downloadPdbFromAlphafold(
  name: string,
  outputZip: JSZip,
  csvContent: string[]
) {
  const proteinData = await searchProtein(name);
  if (!proteinData) {
    throw new Error(`Protein data not found for ID: ${name}`);
  }

  const pdbUrl = await getPredictionPdbUrl(name);
  if (!pdbUrl) {
    throw new Error(`PDB URL not found for ID: ${name}`);
  }

  // Add protein data to CSV content
  csvContent.push(
    `${proteinData.uniprotAccession},${proteinData.isReviewed},${proteinData.globalMetricValue},${proteinData.sequenceLength}`
  );

  // Download PDB file
  const response = await fetch(pdbUrl);
  if (response.ok) {
    const data = await response.arrayBuffer();
    outputZip.folder("pdb")?.file(`${name}.pdb`, data);
  } else {
    throw new Error(`${response.status} - ${pdbUrl}`);
  }
}

export async function downloadAllPdbFromAlphafold(
  nameList: string[]
): Promise<JSZip> {
  const outputZip = new JSZip();
  const csvContent = [
    "uniprotAccession,isReviewed,globalMetricValue,sequenceLength",
  ];
  const batchSize = 100;

  for (let i = 0; i < nameList.length; i += batchSize) {
    const batch = nameList.slice(i, i + batchSize);
    await Promise.all(
      batch.map((name) => downloadPdbFromAlphafold(name, outputZip, csvContent))
    );
  }

  // Add CSV file to ZIP
  outputZip.file("proteins.csv", csvContent.join("\n"));

  return outputZip;
}
