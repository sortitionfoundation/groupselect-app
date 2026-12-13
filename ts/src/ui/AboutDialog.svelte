<script lang="ts">
  import { Button, Modal } from "@sf/base-app";

  interface Props {
    version: string;
    onclose: () => void;
  }
  let { version, onclose }: Props = $props();
</script>

<Modal title="About GroupSelect" width="36rem" {onclose}>
  <p><strong>GroupSelect App by Sortition Foundation</strong></p>
  <p>Version: {version}</p>
  <p>
    GroupSelect is free and open source software, licensed under the
    <a href="https://www.gnu.org/licenses/gpl-3.0.html" target="_blank" rel="noopener noreferrer"
      >GNU General Public License v3</a
    >. Source code is available at
    <a href="https://github.com/sortitionfoundation/groupselect-app" target="_blank" rel="noopener noreferrer"
      >github.com/sortitionfoundation/groupselect-app</a
    >.
  </p>
  <p>
    This software was created by Philipp C. Verpoort while an Associate at the
    <a href="https://www.sortitionfoundation.org" target="_blank" rel="noopener noreferrer"
      >Sortition Foundation</a
    >. The initial funding for the development was provided by the
    <a href="https://www.involve.org.uk/" target="_blank" rel="noopener noreferrer">Involve Foundation</a>.
  </p>
  <p>
    All calculations run on this device, in your browser or desktop app: participant data is never uploaded.
    The app is built with <a href="https://svelte.dev" target="_blank" rel="noopener noreferrer">Svelte</a> and
    <a href="https://pyodide.org" target="_blank" rel="noopener noreferrer">Pyodide</a> (Python in WebAssembly) with
    <a href="https://pandas.pydata.org" target="_blank" rel="noopener noreferrer">pandas</a>
    and <a href="https://numpy.org" target="_blank" rel="noopener noreferrer">NumPy</a>. Third-party licence notices
    are listed in <b>THIRD_PARTY_LICENSES.txt</b>.
  </p>
  {#snippet footer()}
    <Button variant="primary" autofocus onclick={onclose}>Close</Button>
  {/snippet}
</Modal>

<style>
  p {
    margin: 0 0 10px;
  }
  a {
    color: var(--sf-accent);
  }
</style>
