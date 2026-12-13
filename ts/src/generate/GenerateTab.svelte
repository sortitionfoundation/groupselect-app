<script lang="ts">
  import FieldsGroup from "./FieldsGroup.svelte";
  import ManualsGroup from "./ManualsGroup.svelte";
  import SettingsGroup from "./SettingsGroup.svelte";
</script>

<div class="tab">
  <FieldsGroup />
  <div class="bottom">
    <ManualsGroup />
    <SettingsGroup />
  </div>
</div>

<style>
  .tab {
    flex: 1;
    min-height: 0;
    overflow: auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 10px;
  }
  .bottom {
    display: grid;
    grid-template-columns: minmax(14rem, 1fr) minmax(20rem, 2fr);
    gap: 12px;
    align-items: start;
  }
  @media (max-width: 800px) {
    .bottom {
      grid-template-columns: 1fr;
    }
  }
</style>
