// Scrambled-text reveal. The winner is already chosen server-side; this only animates it.
// Length wanders (short..long) and eases to the real length; characters lock at random
// moments spread over the duration, then the full name is shown.
const Reveal = (() => {
  const CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz';
  const rc = () => CHARS[Math.floor(Math.random() * CHARS.length)];

  function run(el, target, seconds, onDone) {
    const total = seconds * 1000;
    const n = target.length;
    // Lock time for each position: random within the last ~85% of the run, so the tail resolves last.
    const lockAt = [...target].map(ch => ch === ' ' ? 0 : total * (0.15 + 0.85 * Math.random()));
    const start = performance.now();
    let last = 0;
    // Pick a wandering length that eases toward n.
    const lengthAt = t => {
      const wander = Math.round((1 - t) * (Math.random() * 2 - 1) * Math.max(3, n * 0.6));
      return Math.max(1, n + wander);
    };

    function frame(now) {
      const elapsed = now - start;
      if (elapsed >= total) {
        el.textContent = target;
        return onDone && onDone();
      }
      // Faster flicker early, slower as it settles (interval 35ms -> 110ms).
      const t = elapsed / total;
      if (now - last >= 35 + 75 * t * t) {
        last = now;
        const len = lengthAt(t);
        let out = '';
        for (let i = 0; i < len; i++) {
          out += i < n && elapsed >= lockAt[i] ? target[i] : (i < n && target[i] === ' ' ? ' ' : rc());
        }
        el.textContent = out;
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }
  return {run};
})();
