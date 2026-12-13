<script lang="ts">
  import { untrack } from "svelte";
  import { AppShell, Button, type TabSpec } from "@sf/base-app";
  import type { ExportTree, ParticipantsMeta } from "./api/types";
  import ExportDialog from "./exporting/ExportDialog.svelte";
  import AdvancedDialog from "./generate/AdvancedDialog.svelte";
  import GenerateTab from "./generate/GenerateTab.svelte";
  import ManualDialog from "./generate/ManualDialog.svelte";
  import ImportDialog from "./importing/ImportDialog.svelte";
  import { buildMenus } from "./menus";
  import ParticipantsTab from "./participants/ParticipantsTab.svelte";
  import ResultsTab from "./results/ResultsTab.svelte";
  import { GroupSelectApp, type TabId } from "./state/app";
  import { setApp } from "./state/context";
  import { useStore, useView } from "./state/useView.svelte";
  import AboutDialog from "./ui/AboutDialog.svelte";
  import PromptDialog from "./ui/PromptDialog.svelte";

  interface Props {
    app: GroupSelectApp;
  }
  let { app: appProp }: Props = $props();
  // The controller is fixed for the life of the page.
  const app = untrack(() => appProp);
  setApp(app);

  const APP_NAME = "GroupSelect";
  const tabs: TabSpec[] = [
    { id: "participants", label: "Participants" },
    { id: "generate", label: "Generate" },
    { id: "results", label: "Results" },
  ];

  const status = useStore(app.status, null);
  const clientState = useStore(app.client.state, "booting");
  const boot = useStore(app.client.boot, { phase: null, fraction: null });
  const modal = useStore(app.modal, null);
  const catalog = useStore(app.catalog, null);
  const recent = useStore(app.files.recentFiles, []);
  const meta = useView<ParticipantsMeta>(app.views, "participants.meta");
  const exportTree = useView<ExportTree>(app.views, "export.tree");

  let activeTab = $state<TabId>("participants");
  $effect(() => app.activeTab.subscribe((t) => (activeTab = t)));
  $effect(() => app.activeTab.set(activeTab));

  const hasData = $derived(Boolean(meta.view?.hasData));
  const menus = $derived(
    buildMenus(app, {
      recent: recent.value,
      canReopen: app.files.canReopen,
      catalog: catalog.value,
      hasData,
      canRepeatExport: hasData && exportTree.view?.settings != null,
    }),
  );

  const tracker = {
    stepLabel: "Round",
    stepActivity: "optimising…",
    phaseCaptions: {
      preparing: "Preparing…",
      scoring: "Scoring the result…",
      storing: "Storing the groups…",
      attempts: "Trying allocations…",
    },
  };
</script>

<AppShell
  appName={APP_NAME}
  {menus}
  {tabs}
  bind:activeTab
  status={status.value}
  clientState={clientState.value}
  boot={boot.value}
  busy={app.busy}
  dialogs={app.dialogs}
  {tracker}
>
  {#snippet tab(id)}
    {#if id === "participants"}
      <ParticipantsTab />
    {:else if id === "generate"}
      <GenerateTab />
    {:else}
      <ResultsTab />
    {/if}
  {/snippet}

  {#snippet welcome()}
    <div class="welcome">
      <h2>Split participants into discussion groups</h2>
      <p>
        GroupSelect takes a spreadsheet of participants and divides them into smaller table groups, diversified
        across the fields you choose. Everything is calculated on this device: no participant data is uploaded.
      </p>
      <div class="actions">
        <Button variant="primary" onclick={() => app.newProject()}>New project</Button>
        <Button onclick={() => app.openProject()}>Open project…</Button>
      </div>
      <ol>
        <li>Create a project, then import a spreadsheet (Data → Import file) or load an example.</li>
        <li>Choose how each column is used on the Generate tab.</li>
        <li>Generate groups and adjust them by dragging on the Results tab.</li>
        <li>Export the result as an Excel workbook or CSV file.</li>
      </ol>
    </div>
  {/snippet}

  {#snippet statusbar()}
    {#if meta.view?.hasData}
      <span>{meta.view.title} · {meta.view.nRows} participants</span>
    {/if}
  {/snippet}
</AppShell>

{#if modal.value}
  {@const m = modal.value}
  {#if m.kind === "import"}
    {#key m.upload.file_token}<ImportDialog upload={m.upload} />{/key}
  {:else if m.kind === "export"}
    <ExportDialog tree={m.tree} />
  {:else if m.kind === "manual"}
    <ManualDialog />
  {:else if m.kind === "advanced"}
    <AdvancedDialog />
  {:else if m.kind === "about"}
    <AboutDialog version={status.value?.app_version ?? ""} onclose={() => app.closeModal()} />
  {:else if m.kind === "prompt"}
    <PromptDialog
      title={m.title}
      label={m.label}
      initial={m.initial}
      confirmLabel={m.confirmLabel}
      allowEmpty={m.allowEmpty}
      onanswer={m.resolve}
    />
  {/if}
{/if}

<style>
  .welcome {
    max-width: 38rem;
    margin: 0 auto;
    text-align: left;
    color: var(--sf-fg);
  }
  h2 {
    margin: 0 0 8px;
  }
  .actions {
    display: flex;
    gap: 10px;
    margin: 16px 0;
  }
  ol {
    color: var(--sf-fg-muted);
    padding-left: 1.2rem;
  }
</style>
