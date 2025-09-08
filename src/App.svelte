<script lang="ts">
  import { fade } from "svelte/transition";
  import type { DataSource, DataType } from "./types";
  import { DATA_TYPES, DATA_SOURCES } from "./referentials";
  import DownloadForm from "./lib/DownloadForm.svelte";

  let selectedDataType: DataType | null = $state(null);
  let selectedDataSource: DataSource | null = $state(null);

  let filteredDataSources: DataSource[] = $derived(
    DATA_SOURCES.filter((s) => selectedDataType?.sources.includes(s.id))
  );
</script>

<main class="container">
  <h1>🧬 Bio Data Downloader ⬇️</h1>

  <div id="dataSelector" class="grid">
    <label>
      Data type:
      <select
        id="dataTypeSelector"
        bind:value={selectedDataType}
        onchange={() => (selectedDataSource = null)}
      >
        <option selected disabled value="">Select an option...</option>
        {#each DATA_TYPES as dataType}
          <option value={dataType}>{dataType.name}</option>
        {/each}
      </select>
    </label>

    <label>
      Data Source:
      <select id="dataSourceSelector" bind:value={selectedDataSource}>
        <option selected disabled value="">Select an option...</option>
        {#each filteredDataSources as dataSource}
          <option value={dataSource}>{dataSource.name}</option>
        {/each}
      </select>
    </label>
  </div>

  {#if selectedDataType && selectedDataSource}
    <div in:fade>
      <DownloadForm
        dataType={selectedDataType}
        dataSource={selectedDataSource}
      />
    </div>
  {:else}
    <p>Select an option.</p>
  {/if}
</main>
