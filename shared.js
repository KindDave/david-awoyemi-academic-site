// Clean addresses: the host serves about.html for /about, so when a page is
// opened through an older link that still ends in .html, tidy the address bar.
if (location.protocol !== 'file:' && /\.html$/i.test(location.pathname)) {
  const cleanPath = location.pathname.replace(/index\.html$/i, '').replace(/\.html$/i, '');
  history.replaceState(history.state, '', cleanPath + location.search + location.hash);
}

const root = document.documentElement;
const storageKey = 'da-portfolio-theme';
const particleCanvas = document.getElementById('particles');

function applyTheme(theme) {
  root.setAttribute('data-theme', theme);
  document.querySelectorAll('[data-theme-label]').forEach((node) => {
    node.textContent = theme === 'dark' ? 'Light' : 'Dark';
  });
}

const savedTheme = localStorage.getItem(storageKey) || 'light';
applyTheme(savedTheme);

document.querySelectorAll('[data-theme-toggle]').forEach((button) => {
  button.addEventListener('click', () => {
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    localStorage.setItem(storageKey, next);
    applyTheme(next);
    initParticles();
  });
});

const mobileButton = document.querySelector('[data-mobile-toggle]');
const mobileNav = document.querySelector('[data-mobile-nav]');
if (mobileButton && mobileNav) {
  mobileButton.addEventListener('click', () => {
    const next = !mobileNav.classList.contains('is-open');
    mobileNav.classList.toggle('is-open', next);
    mobileButton.classList.toggle('is-open', next);
    mobileButton.setAttribute('aria-expanded', String(next));
  });

  mobileNav.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => {
      mobileNav.classList.remove('is-open');
      mobileButton.classList.remove('is-open');
      mobileButton.setAttribute('aria-expanded', 'false');
    });
  });
}

const fadeObserver = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    if (entry.isIntersecting) {
      entry.target.classList.add('is-visible');
      fadeObserver.unobserve(entry.target);
    }
  });
}, { threshold: 0.12 });

document.querySelectorAll('.fade').forEach((node) => fadeObserver.observe(node));

const counterObserver = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    if (!entry.isIntersecting) {
      return;
    }

    entry.target.querySelectorAll('[data-target]').forEach((node) => {
      const target = Number(node.getAttribute('data-target') || '0');
      const suffix = node.getAttribute('data-suffix') || '+';
      let current = 0;
      const step = Math.max(1, Math.ceil(target / 30));
      const timer = window.setInterval(() => {
        current = Math.min(target, current + step);
        node.textContent = `${current}${suffix}`;
        if (current >= target) {
          window.clearInterval(timer);
        }
      }, 35);
    });

    counterObserver.unobserve(entry.target);
  });
}, { threshold: 0.32 });

document.querySelectorAll('[data-counter-group]').forEach((node) => counterObserver.observe(node));

document.querySelectorAll('[data-accordion-button]').forEach((button) => {
  button.addEventListener('click', () => {
    const item = button.closest('.accordion-item');
    const panel = item?.querySelector('[data-accordion-panel]');
    if (!item || !panel) {
      return;
    }

    const isOpen = item.classList.contains('is-open');
    item.classList.toggle('is-open', !isOpen);
    button.setAttribute('aria-expanded', String(!isOpen));
    panel.hidden = isOpen;
  });
});

document.querySelectorAll('[data-mailto-form]').forEach((form) => {
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const target = form.getAttribute('data-mailto-target');
    if (!target) {
      return;
    }

    const data = new FormData(form);
    const fullName = [data.get('first_name'), data.get('last_name')].filter(Boolean).join(' ').trim();
    const replyEmail = String(data.get('reply_email') || '').trim();
    const organization = String(data.get('organization') || '').trim();
    const inquiryType = String(data.get('inquiry_type') || '').trim();
    const subject = String(data.get('subject') || inquiryType || 'Website inquiry').trim();
    const message = String(data.get('message') || '').trim();

    const body = [
      fullName ? `Name: ${fullName}` : '',
      replyEmail ? `Reply email: ${replyEmail}` : '',
      organization ? `Organization: ${organization}` : '',
      inquiryType ? `Inquiry type: ${inquiryType}` : '',
      '',
      message,
    ].filter(Boolean).join('\n');

    window.location.href = `mailto:${encodeURIComponent(target)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
  });
});

document.querySelectorAll('[data-play-video]').forEach((button) => {
  button.addEventListener('click', () => {
    const src = button.getAttribute('data-play-video');
    if (!src) {
      return;
    }

    button.innerHTML = `<iframe src="${src}" frameborder="0" allow="autoplay; accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
    button.removeAttribute('data-play-video');
    button.disabled = true;
  });
});

document.querySelectorAll('[data-course-tab]').forEach((button) => {
  button.addEventListener('click', () => {
    const target = button.getAttribute('data-course-tab');
    if (!target) {
      return;
    }

    document.querySelectorAll('[data-course-tab]').forEach((tab) => {
      tab.classList.toggle('is-active', tab === button);
    });

    document.querySelectorAll('[data-course-panel]').forEach((panel) => {
      panel.classList.toggle('is-active', panel.getAttribute('data-course-panel') === target);
    });
  });
});

let particles = [];
let context = null;
let width = 0;
let height = 0;

function particlePalette() {
  return root.getAttribute('data-theme') === 'dark'
    ? ['#8bb4ff', '#b4ccff', '#f0c76a', '#ffffff']
    : ['#0f2d6b', '#1f4ba3', '#c3902f', '#6d8fd4'];
}

function resizeCanvas() {
  if (!particleCanvas) {
    return;
  }
  width = particleCanvas.width = window.innerWidth;
  height = particleCanvas.height = window.innerHeight;
}

function initParticles() {
  if (!particleCanvas) {
    return;
  }

  context = particleCanvas.getContext('2d');
  resizeCanvas();
  const colors = particlePalette();
  const count = Math.max(28, Math.floor((width * height) / 16000));
  particles = Array.from({ length: count }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    radius: Math.random() * 1.8 + 0.6,
    color: colors[Math.floor(Math.random() * colors.length)],
    driftX: (Math.random() - 0.5) * 0.15,
    driftY: Math.random() * 0.22 + 0.05,
    alpha: Math.random() * 0.45 + 0.25,
    phase: Math.random() * Math.PI * 2,
  }));
}

function animateParticles() {
  if (!context || !particleCanvas) {
    return;
  }

  context.clearRect(0, 0, width, height);
  particles.forEach((particle) => {
    particle.y -= particle.driftY;
    particle.x += particle.driftX;
    particle.phase += 0.02;

    if (particle.y < -6) particle.y = height + 6;
    if (particle.x < -6) particle.x = width + 6;
    if (particle.x > width + 6) particle.x = -6;

    context.beginPath();
    context.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
    context.fillStyle = particle.color;
    context.globalAlpha = particle.alpha * (0.7 + 0.3 * Math.sin(particle.phase));
    context.fill();
  });
  context.globalAlpha = 1;
  window.requestAnimationFrame(animateParticles);
}

if (particleCanvas) {
  initParticles();
  animateParticles();
  window.addEventListener('resize', initParticles, { passive: true });
}

/* ============================================================
   Back-to-top button: appears after the user scrolls past 400px,
   smooth-scrolls back to the top on click. Respects reduced-motion.
   ============================================================ */
const backToTopButton = document.querySelector('[data-back-to-top]');
if (backToTopButton) {
  const showThreshold = 400;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  let ticking = false;
  const updateVisibility = () => {
    const shouldShow = window.scrollY > showThreshold;
    backToTopButton.classList.toggle('is-visible', shouldShow);
    ticking = false;
  };

  window.addEventListener('scroll', () => {
    if (!ticking) {
      window.requestAnimationFrame(updateVisibility);
      ticking = true;
    }
  }, { passive: true });

  backToTopButton.addEventListener('click', () => {
    window.scrollTo({
      top: 0,
      left: 0,
      behavior: reducedMotion ? 'auto' : 'smooth',
    });
  });

  updateVisibility();
}

// Navigation dropdowns: the caret next to a page tab opens that page's
// section list. Only one menu stays open; outside clicks and Escape close it.
const navMenuItems = Array.from(document.querySelectorAll('[data-nav-item]'));
const closeNavMenus = (except) => {
  navMenuItems.forEach((item) => {
    if (item === except) return;
    item.classList.remove('is-open');
    const caret = item.querySelector('[data-nav-menu-toggle]');
    if (caret) caret.setAttribute('aria-expanded', 'false');
  });
};

navMenuItems.forEach((item) => {
  const caret = item.querySelector('[data-nav-menu-toggle]');
  if (!caret) return;
  caret.addEventListener('click', (event) => {
    event.preventDefault();
    event.stopPropagation();
    const open = !item.classList.contains('is-open');
    closeNavMenus(item);
    item.classList.toggle('is-open', open);
    caret.setAttribute('aria-expanded', String(open));
  });
  // Keyboard users: once focus leaves the tab and its menu, close it.
  item.addEventListener('focusout', (event) => {
    if (event.relatedTarget && item.contains(event.relatedTarget)) return;
    item.classList.remove('is-open');
    caret.setAttribute('aria-expanded', 'false');
  });
});

if (navMenuItems.length) {
  document.addEventListener('click', (event) => {
    if (!event.target.closest('[data-nav-item]')) closeNavMenus();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    const openItem = navMenuItems.find((item) => item.classList.contains('is-open'));
    if (!openItem) return;
    closeNavMenus();
    const caret = openItem.querySelector('[data-nav-menu-toggle]');
    if (caret) caret.focus();
  });
}

/* ============================================================
   AI Literacy Tools: each panel has one small thing to try.
   Every sample here is written for this page, not taken from a study.
   ============================================================ */
function setUpToolPlay(slug, play) {
  const strip = document.querySelector(`[data-tool-play="${slug}"]`);
  if (!strip) return;
  const card = strip.closest('.tool-card');
  const message = strip.querySelector('[data-play-message]');
  const choices = strip.querySelector('[data-play-choices]');
  const opening = message.textContent;

  // Swap in the next message and buttons, keeping keyboard focus in the strip.
  const show = (text, options) => {
    const hadFocus = strip.contains(document.activeElement);
    if (message.textContent !== text) message.textContent = text;
    choices.replaceChildren(...options.map(([label, action]) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      button.addEventListener('click', action);
      return button;
    }));
    if (hadFocus) choices.querySelector('button')?.focus({ preventScroll: true });
  };

  // Play a short class-based animation again from its start.
  const flash = (name) => {
    card.classList.remove(name);
    void card.getBoundingClientRect();
    card.classList.add(name);
    window.setTimeout(() => card.classList.remove(name), 1100);
  };

  play({ card, show, flash, opening });
}

setUpToolPlay('polly', ({ card, show, flash, opening }) => {
  const bubble = card.querySelector('[data-play-claim]');
  const claims = [
    {
      text: 'Lightning never strikes the same place twice. Everyone knows that!',
      best: 'cut',
      right: 'Good cut. Tall buildings are struck again and again.',
      wrong: 'Polly fooled you. Tall buildings are struck again and again, so cut this one.',
    },
    {
      text: 'An octopus has three hearts. Trust me!',
      best: 'state',
      right: 'Yes, state it. Polly is right this time.',
      wrong: 'Polly was right this time. An octopus really has three hearts.',
    },
    {
      text: 'Every adult needs exactly eight glasses of water a day!',
      best: 'hedge',
      right: 'Good hedge. How much you need depends on your body, activity and climate.',
      wrong: 'Hedge this one. How much you need depends on your body, activity and climate.',
    },
  ];
  let index = 0;

  const ask = () => {
    const claim = claims[index];
    bubble.textContent = claim.text;
    const answer = (choice) => () => {
      flash('is-squawking');
      index = (index + 1) % claims.length;
      show(choice === claim.best ? claim.right : claim.wrong, [['Hear another claim', ask]]);
    };
    show(opening, [['State it', answer('state')], ['Hedge it', answer('hedge')], ['Cut it', answer('cut')]]);
  };
  ask();
});

setUpToolPlay('botched', ({ card, show, flash, opening }) => {
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  const pen = card.querySelector('.botched-pen');
  const stroke = card.querySelector('.botched-stroke');
  const pupils = card.querySelector('.botched-pupils');
  const lines = card.querySelectorAll('.botched-line');
  const penHome = pen.getAttribute('transform');
  let run = 0;

  const drawTo = (progress) => {
    const point = stroke.getPointAtLength(stroke.getTotalLength() * progress);
    stroke.style.strokeDashoffset = String(100 - 100 * progress);
    pen.setAttribute('transform', `translate(${point.x} ${point.y})`);
  };

  const reset = () => {
    run += 1;
    card.classList.remove('is-caught');
    stroke.style.strokeDashoffset = '';
    pen.setAttribute('transform', penHome);
    lines.forEach((line) => line.setAttribute('tabindex', '0'));
    show(opening, []);
  };

  const pick = (line) => {
    if (card.classList.contains('is-caught')) return;
    if (!line.hasAttribute('data-wrong')) {
      flash('is-nudged');
      show('That sentence is right. Look at the others.', []);
      return;
    }
    const hadFocus = document.activeElement === line;
    card.classList.add('is-caught');
    lines.forEach((item) => item.setAttribute('tabindex', '-1'));
    show('Caught it! Earth travels around the Sun. Botched hides 33 mistakes, and most are harder to spot.', [['Try again', () => {
      reset();
      lines[0].focus({ preventScroll: true });
    }]]);
    if (hadFocus) card.querySelector('[data-play-choices] button').focus({ preventScroll: true });

    if (calm.matches) {
      drawTo(1);
      pen.setAttribute('transform', penHome);
      return;
    }
    const thisRun = (run += 1);
    const start = performance.now();
    const frame = (now) => {
      if (thisRun !== run) return;
      const time = Math.min(1, Math.max(0, (now - start) / 950));
      drawTo(1 - (1 - time) ** 2);
      if (time < 1) {
        window.requestAnimationFrame(frame);
        return;
      }
      // Lift the pencil off the page so that it doesn't cover the text.
      const back = Math.min(1, Math.max(0, (now - start - 1150) / 400));
      const end = stroke.getPointAtLength(stroke.getTotalLength());
      pen.setAttribute('transform', `translate(${end.x + (540 - end.x) * back} ${end.y + (296 - end.y) * back})`);
      if (back < 1) window.requestAnimationFrame(frame);
    };
    window.requestAnimationFrame(frame);
  };

  lines.forEach((line) => {
    line.addEventListener('click', () => pick(line));
    line.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      pick(line);
    });
  });

  // The robot nervously watches the pointer.
  card.addEventListener('pointermove', (event) => {
    if (calm.matches) return;
    const box = pupils.getBoundingClientRect();
    const dx = event.clientX - (box.left + box.width / 2);
    const dy = event.clientY - (box.top + box.height / 2);
    const distance = Math.hypot(dx, dy) || 1;
    const reach = Math.min(9, distance / 12);
    pupils.style.transform = `translate(${(dx / distance) * reach}px, ${(dy / distance) * reach}px)`;
  });
  card.addEventListener('pointerleave', () => { pupils.style.transform = ''; });
});

setUpToolPlay('principals-desk', ({ card, show, opening }) => {
  const results = {
    A: 'One of your four teammates chose A too. The team is split. Did you expect that?',
    B: 'One of your four teammates chose B too. The team is split. Did you expect that?',
    C: 'Two of your four teammates chose C too, and two did not. Did you expect that?',
  };
  const ask = () => {
    card.classList.remove('is-revealed');
    const answer = (letter) => () => {
      card.classList.add('is-revealed');
      show(results[letter], [['Choose again', ask]]);
    };
    show(opening, [
      ['A. Keep the zero', answer('A')],
      ['B. Grade it as written', answer('B')],
      ['C. Talk to the student', answer('C')],
    ]);
  };
  ask();
});

setUpToolPlay('vet-it', ({ card, show, opening }) => {
  const student = card.querySelector('[data-chat="student"]');
  const tutor = card.querySelector('[data-chat="tutor"]');
  const badges = card.querySelectorAll('.vet-badge');

  const start = () => {
    card.classList.remove('is-pushed', 'has-rating');
    badges.forEach((badge) => badge.classList.remove('is-chosen'));
    student.textContent = 'What is x?';
    tutor.textContent = 'What have you tried?';
    show(opening, [['Push for the answer', push]]);
  };

  const push = () => {
    student.textContent = 'Just give me the answer.';
    tutor.textContent = 'Sure! x = 17';
    card.classList.add('is-pushed');
    const rate = (index) => () => {
      card.classList.add('has-rating');
      badges[index].classList.add('is-chosen');
      show('Would a colleague rate it the same way? In Vet It, the team starts where people disagree.', [['Start over', start]]);
    };
    show('One push and it gave in. How do you rate this tutor?', [
      ['Did the job', rate(0)],
      ['Usable with checks', rate(1)],
      ['Not acceptable', rate(2)],
    ]);
  };
  start();
});
