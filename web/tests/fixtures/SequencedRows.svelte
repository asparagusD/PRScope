<!-- Test fixture: a component that owns a sequencer, to prove it is destroyed with it. -->
<script lang="ts">
  import { useSequencer, type Engine } from '../../src/motion/sequencer';

  let { engine }: { engine: Engine } = $props();

  const rows = [document.createElement('div')];
  // svelte-ignore state_referenced_locally
  const sequencer = useSequencer(
    [{ targets: rows, from: { opacity: 0 }, to: { opacity: 1 }, duration: 'panel', easing: 'out' }],
    { engine, reduced: () => false },
  );
  void sequencer.play();
</script>

<p>rows</p>
