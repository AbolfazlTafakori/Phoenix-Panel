const CanvasEngine = {
  init() {
    const canvas = document.getElementById('cyberCanvas');
    const ctx = canvas.getContext('2d');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let w,
      h,
      dpr,
      particles = [];
    const mouse = { x: -999, y: -999 };
    let gridOffset = 0;

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = window.innerWidth;
      h = window.innerHeight;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const count = Math.min(62, Math.floor((w * h) / 22000));
      particles = Array.from({ length: count }, () => ({
        x: Math.random() * w,
        y: Math.random() * h,
        vx: (Math.random() - 0.5) * 0.4,
        vy: (Math.random() - 0.5) * 0.4,
        r: Math.random() * 1.8 + 0.9,
        type: Math.random() > 0.65 ? 'crimson' : 'cyan',
      }));
    };

    window.addEventListener('resize', resize);
    window.addEventListener('mousemove', (e) => {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
      const px = (e.clientX / w - 0.5) * 26;
      const py = (e.clientY / h - 0.5) * 26;
      const a1 = document.getElementById('aurora1');
      const a2 = document.getElementById('aurora2');
      if (a1) a1.style.transform = `translate(${px}px, ${py}px)`;
      if (a2) a2.style.transform = `translate(${-px}px, ${-py}px)`;
    });
    resize();

    const draw = () => {
      if (canvas.hidden || document.hidden) {
        if (!reduced) requestAnimationFrame(draw);
        return;
      }
      ctx.clearRect(0, 0, w, h);

      // Subtle cyber perspective grid at bottom
      gridOffset = (gridOffset + 0.35) % 44;
      ctx.strokeStyle = 'rgba(0, 229, 255, 0.035)';
      ctx.lineWidth = 1;
      for (let x = 0; x < w; x += 64) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = gridOffset; y < h; y += 44) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }

      // Particles & dynamic lines
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        p.x += p.vx;
        p.y += p.vy;
        if (p.x < 0 || p.x > w) p.vx *= -1;
        if (p.y < 0 || p.y > h) p.vy *= -1;

        const md = Math.hypot(p.x - mouse.x, p.y - mouse.y);
        if (md < 170) {
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(mouse.x, mouse.y);
          ctx.strokeStyle = `rgba(255, 0, 0, ${(1 - md / 170) * 0.32})`;
          ctx.lineWidth = 1;
          ctx.stroke();
        }

        for (let j = i + 1; j < particles.length; j++) {
          const q = particles[j];
          const d = Math.hypot(p.x - q.x, p.y - q.y);
          if (d < 140) {
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(q.x, q.y);
            ctx.strokeStyle =
              p.type === 'crimson'
                ? `rgba(255, 0, 0, ${(1 - d / 140) * 0.14})`
                : `rgba(0, 229, 255, ${(1 - d / 140) * 0.12})`;
            ctx.lineWidth = 0.8;
            ctx.stroke();
          }
        }

        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = p.type === 'crimson' ? 'rgba(255, 0, 0, 0.75)' : 'rgba(0, 229, 255, 0.65)';
        ctx.fill();
      }
      if (!reduced) requestAnimationFrame(draw);
    };
    this.still = () => {
      if (reduced) draw();
    };
    if (reduced) window.addEventListener('resize', draw);
    draw();
  },
};

// Only the hovered control receives a pointer-driven animation.
const MotionEngine = {
  bindInteractive() {
    const motion = matchMedia('(prefers-reduced-motion: reduce)'),
      fine = matchMedia('(hover:hover) and (pointer:fine)');
    document.querySelectorAll('.spotlight').forEach((el) => {
      let frame = 0,
        lastX = 0,
        lastY = 0;
      const hero = el.classList.contains('hero-card');
      function paint() {
        frame = 0;
        if (!el.isConnected || motion.matches || !fine.matches) return;
        const rect = el.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const x = lastX - rect.left,
          y = lastY - rect.top;
        el.style.setProperty('--mx', x + 'px');
        el.style.setProperty('--my', y + 'px');
        if (hero) {
          el.style.setProperty('--pitch', (0.5 - y / rect.height) * 3.2 + 'deg');
          el.style.setProperty('--yaw', (x / rect.width - 0.5) * 3.2 + 'deg');
        }
      }
      el.onpointermove = (e) => {
        if (e.pointerType === 'touch' || !fine.matches || motion.matches) return;
        lastX = e.clientX;
        lastY = e.clientY;
        if (!frame) frame = requestAnimationFrame(paint);
      };
      el.onpointerleave = el.onpointercancel = () => {
        if (frame) cancelAnimationFrame(frame);
        frame = 0;
        el.style.removeProperty('--pitch');
        el.style.removeProperty('--yaw');
      };
    });
  },
};
let navReturn = null;
function navPosition() {
  const item = document.querySelector('.pvNav .navTrace') || document.querySelector('.pvNav [aria-current]');
  if (!item || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const r = item.getBoundingClientRect();
  return { left: r.left, width: r.width, top: r.top };
}
function moveNav(from) {
  const item = document.querySelector('.pvNav [aria-current]');
  document.querySelectorAll('.pvNav .navTrace').forEach((el) => el.remove());
  if (!item) return;
  const frame = document.createElement('i');
  frame.className = 'navTrace';
  frame.setAttribute('aria-hidden', 'true');
  item.prepend(frame);
  if (!from || !frame.animate || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const to = frame.getBoundingClientRect();
  if (Math.abs(to.top - from.top) > 6 || !to.width || Math.abs(from.left - to.left) < 1) return;
  frame.animate(
    [
      { transform: `translateX(${from.left - to.left}px) scaleX(${from.width / to.width})` },
      { transform: 'translateX(0px) scaleX(1)' },
    ],
    { duration: 365, easing: 'cubic-bezier(.18,.8,.24,1)' },
  );
  const glyph = item.querySelector('svg');
  if (glyph)
    glyph.animate([{ transform: 'scale(.88)' }, { transform: 'scale(1.09)' }, { transform: 'scale(1)' }], {
      duration: 330,
    });
}
function holdNav(title) {
  const key = title === 'آموزش‌ها' ? 'lessons' : title === 'راهنمای ورود' ? 'help' : '';
  const next = key && document.querySelector('.pvNav [data-a="' + key + '"]');
  if (!next) return;
  const pos = navPosition(),
    current = document.querySelector('.pvNav [aria-current]');
  navReturn = { current, next };
  current?.removeAttribute('aria-current');
  next.setAttribute('aria-current', 'true');
  moveNav(pos);
}
function releaseNav() {
  if (!navReturn) return;
  const { current, next } = navReturn,
    pos = navPosition();
  navReturn = null;
  next.removeAttribute('aria-current');
  current?.setAttribute('aria-current', 'page');
  moveNav(pos);
}

