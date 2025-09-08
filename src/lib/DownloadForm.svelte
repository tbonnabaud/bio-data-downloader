<script lang="ts">
  import type { DataSource, DataType } from "../types";
  import { splitTextData } from "../common";
  import { getDownloadFunction } from "../downloadFunctions";
  import { fade } from "svelte/transition";

  interface Props {
    dataType: DataType;
    dataSource: DataSource;
  }

  let { dataType, dataSource }: Props = $props();
  let inputTextData = $state("");
  let loading = $state(false);
  let errorMessage = $state("");

  async function downloadFiles() {
    loading = true;
    errorMessage = "";
    const nameList: string[] = splitTextData(inputTextData);

    try {
      const downloadFunction = getDownloadFunction(dataType.id, dataSource.id);
      const outputZip = await downloadFunction(nameList);

      // Create a Blob containing the zipped file data
      // It then creates a temporary anchor (`<a>`)
      // element, sets its `href` to a URL pointing to the Blob, and its `download`
      // attribute to a user-friendly filename. Finally, it programmatically clicks
      // the link to initiate the download.
      const zipBlob = await outputZip.generateAsync({ type: "blob" });
      const zipUrl = URL.createObjectURL(zipBlob);
      const link = document.createElement("a");
      link.href = zipUrl;
      link.download = `${dataSource.name}_${dataType.name}_files.zip`.replace(
        /\s+/g,
        "_"
      );
      link.click();
    } catch (error) {
      errorMessage = (error as Error).message;
    } finally {
      loading = false;
    }
  }
</script>

<div>
  <h2>{dataType.name} files from {dataSource.name}</h2>

  <form>
    <label for="textInput" class="form-label">
      Enter IDs (comma-separated):
    </label>

    <textarea
      id="textInput"
      class="form-input"
      rows="10"
      required
      placeholder="Example for PDB files from RCSB: 1KMS,1KMV,1PWM"
      bind:value={inputTextData}
      oninput={() => (errorMessage = "")}
    ></textarea>

    {#if loading}
      <button aria-busy="true" aria-label="Please wait…" class="outline">
        Please wait…
      </button>
    {:else}
      <button
        type="button"
        onclick={downloadFiles}
        disabled={inputTextData == ""}>Download</button
      >
    {/if}
  </form>

  {#if errorMessage}
    <article id="errorMessage" out:fade>{errorMessage}</article>
  {/if}
</div>

<style>
  button {
    width: 100%;
  }

  #errorMessage {
    border: 2px solid #a71f1f;
    text-align: left;
  }
</style>
