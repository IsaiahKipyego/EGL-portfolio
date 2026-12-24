/* Sticky header scroll shadow */
const siteHeader = document.querySelector(".site-header");
if (siteHeader) {
  const onScroll = () => siteHeader.classList.toggle("is-scrolled", window.scrollY > 12);
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
}

/* Mobile menu toggle */
const menuToggle = document.querySelector(".menu-toggle");
const mainNav = document.querySelector("#main-nav");
menuToggle?.addEventListener("click", () => {
  const open = mainNav.classList.toggle("open");
  menuToggle.setAttribute("aria-expanded", String(open));
  menuToggle.textContent = open ? "×" : "☰";
});
mainNav?.querySelectorAll("a").forEach(a => a.addEventListener("click", () => {
  if (mainNav.classList.contains("open")) {
    mainNav.classList.remove("open");
    menuToggle?.setAttribute("aria-expanded", "false");
    if (menuToggle) menuToggle.textContent = "☰";
  }
}));

/* Hero carousel */
const slides = [...document.querySelectorAll(".slide")];
const dots = [...document.querySelectorAll("[data-slide-to]")];
const graphemes = typeof Intl.Segmenter === "function"
  ? new Intl.Segmenter(undefined, { granularity: "grapheme" }) : null;
slides.forEach((slide, slideIndex) => {
  slide.dataset.entryDirection = ["left", "right", "bottom", "top"][slideIndex % 4];
  let position = 0;
  const lines = [...slide.querySelectorAll(".hero-copy h1")];
  const length = lines.reduce((sum, line) => sum + [...line.textContent].length, 0);
  const step = Math.min(85, 3200 / Math.max(length, 1));
  lines.forEach(line => {
    const original = line.textContent;
    const fragment = document.createDocumentFragment();
    const accessibleText = document.createElement("span");
    accessibleText.className = "hero-accessible-text";
    accessibleText.textContent = original;
    fragment.append(accessibleText);
    const visualText = document.createElement("span");
    visualText.setAttribute("aria-hidden", "true");
    original.split(/(\s+)/u).forEach(word => {
      if (!word) return;
      if (/^\s+$/u.test(word)) {
        visualText.append(document.createTextNode(word));
        return;
      }
      const wordSpan = document.createElement("span");
      wordSpan.className = "hero-word";
      wordSpan.setAttribute("aria-hidden", "true");
      const letters = graphemes ? [...graphemes.segment(word)].map(part => part.segment) : [...word];
      letters.forEach(letter => {
        const character = document.createElement("span");
        character.className = "hero-letter";
        character.style.setProperty("--letter-delay", `${position++ * step}ms`);
        character.textContent = letter;
        wordSpan.append(character);
      });
      visualText.append(wordSpan);
    });
    fragment.append(visualText);
    line.replaceChildren(fragment);
  });
  const titleFinished = Math.max(0, position - 1) * step + 800;
  slide.style.setProperty("--badge-delay", `${titleFinished}ms`);
  slide.style.setProperty("--subtitle-delay", `${titleFinished + 450}ms`);
});
let current = 0;
function showSlide(index) {
  if (!slides.length) return;
  current = (index + slides.length) % slides.length;
  slides.forEach((slide, i) => {
    const active = i === current;
    slide.classList.toggle("active", active);
    slide.setAttribute("aria-hidden", String(!active));
    slide.inert = !active;
  });
  dots.forEach((dot, i) => {
    dot.classList.toggle("active", i === current);
    dot.setAttribute("aria-current", i === current ? "true" : "false");
  });
  const count = document.querySelector("[data-count]");
  if (count) count.textContent = `${current + 1} / ${slides.length}`;
}
document.querySelector("[data-prev]")?.addEventListener("click", () => showSlide(current - 1));
document.querySelector("[data-next]")?.addEventListener("click", () => showSlide(current + 1));
dots.forEach(dot => dot.addEventListener("click", () => showSlide(Number(dot.dataset.slideTo))));
showSlide(0);

if (slides.length > 1) {
  const hero = document.querySelector(".hero");
  const pause = document.querySelector("[data-pause]");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let timer, paused = false, hovered = false, focused = false;
  function stopHero() { clearInterval(timer); }
  function startHero() {
    stopHero();
    if (!paused && !hovered && !focused && !reduced.matches && !document.hidden && !document.documentElement.classList.contains("a11y-reduce-motion")) {
      timer = setInterval(() => showSlide(current + 1), 6500);
    }
  }
  pause?.addEventListener("click", () => {
    paused = !paused;
    pause.textContent = paused ? "▶" : "Ⅱ";
    pause.setAttribute("aria-label", paused ? "Play automatic slides" : "Pause automatic slides");
    startHero();
  });
  hero.addEventListener("mouseenter", () => { hovered = true; stopHero(); });
  hero.addEventListener("mouseleave", () => { hovered = false; startHero(); });
  hero.addEventListener("focusin", () => { focused = true; stopHero(); });
  hero.addEventListener("focusout", event => {
    if (!hero.contains(event.relatedTarget)) { focused = false; startHero(); }
  });
  document.addEventListener("visibilitychange", startHero);
  reduced.addEventListener("change", startHero);
  document.addEventListener("a11ychange", startHero);
  startHero();
}

/* Portfolio & Blog category filtering + search */
const filterButtons = [...document.querySelectorAll("[data-filter]")];
const filterCards = [...document.querySelectorAll("[data-category]")];
const portfolioSearch = document.querySelector("#portfolio-search");
const portfolioEmpty = document.querySelector("#portfolio-empty");
let activeFilter = "";
function applyFilters() {
  const query = (portfolioSearch?.value || "").trim().toLowerCase();
  let visible = 0;
  filterCards.forEach(card => {
    const matchesCat = !activeFilter || card.dataset.category === activeFilter;
    const haystack = (card.dataset.search || card.textContent || "").toLowerCase();
    const matchesSearch = !query || haystack.includes(query);
    const show = matchesCat && matchesSearch;
    card.hidden = !show;
    if (show) visible++;
  });
  if (portfolioEmpty) portfolioEmpty.hidden = visible > 0;
}
if (filterButtons.length) {
  filterButtons[0].classList.add("selected");
  filterButtons.forEach(button => button.addEventListener("click", () => {
    activeFilter = button.dataset.filter || "";
    filterButtons.forEach(b => b.classList.toggle("selected", b === button));
    applyFilters();
  }));
}
portfolioSearch?.addEventListener("input", applyFilters);

/* Featured projects horizontal carousel */
const projectTrack = document.querySelector(".project-track");
if (projectTrack) {
  const controls = projectTrack.parentElement.querySelector(".project-controls");
  const pause = controls?.querySelector("[data-project-pause]");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const cards = [...projectTrack.querySelectorAll(":scope > .project")];
  let timer, finishTimer, paused = false, focused = false, moving = false;
  function moveProjects() {
    if (moving || cards.length < 2) return;
    const first = projectTrack.querySelector(":scope > .project");
    const second = first.nextElementSibling;
    const order = [...projectTrack.querySelectorAll(":scope > .project")];
    if (!second) return;
    const step = second.offsetLeft - first.offsetLeft;
    if (step <= 0) return;
    moving = true;
    projectTrack.style.scrollSnapType = "none";
    projectTrack.scrollTo({left: 0, behavior: "instant"});
    const copies = [];
    // Extend the row so the next card can enter even when all cards fit.
    while (projectTrack.scrollWidth < projectTrack.clientWidth + step + 4 && copies.length < cards.length * 3) {
      const copy = order[copies.length % order.length].cloneNode(true);
      copy.setAttribute("aria-hidden", "true");
      copy.inert = true;
      projectTrack.append(copy);
      copies.push(copy);
    }
    projectTrack.scrollTo({left: step, behavior: "smooth"});
    finishTimer = setTimeout(() => {
      first.remove();
      projectTrack.append(first);
      copies.forEach(copy => copy.remove());
      projectTrack.scrollTo({left: 0, behavior: "instant"});
      projectTrack.style.scrollSnapType = "";
      moving = false;
    }, 750);
  }
  function startProjects() {
    clearInterval(timer);
    if (controls) controls.hidden = cards.length < 2;
    if (cards.length > 1 && !paused && !focused && !document.hidden && !reduced.matches &&
        !document.documentElement.classList.contains("a11y-reduce-motion")) {
      timer = setInterval(moveProjects, 4000);
    }
  }
  pause?.addEventListener("click", () => {
    paused = !paused;
    pause.textContent = paused ? "▶" : "Ⅱ";
    pause.setAttribute("aria-label", paused ? "Play automatic project scrolling" : "Pause automatic project scrolling");
    startProjects();
  });
  projectTrack.addEventListener("focusin", () => { focused = true; clearInterval(timer); });
  projectTrack.addEventListener("focusout", event => {
    if (!projectTrack.contains(event.relatedTarget)) { focused = false; startProjects(); }
  });
  window.addEventListener("resize", startProjects);
  document.addEventListener("visibilitychange", startProjects);
  document.addEventListener("a11ychange", startProjects);
  reduced.addEventListener("change", startProjects);
  startProjects();
}

/* Testimonial carousel (for 4+ items) */
const quoteTrack = document.querySelector(".quote-track");
if (quoteTrack) {
  const cards = [...quoteTrack.querySelectorAll(".quote-card")];
  const carousel = quoteTrack.closest(".testimonial-carousel");
  const count = carousel.querySelector("[data-quote-count]");
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  let index = 0, timer;
  function stepWidth() {
    return cards.length > 1 ? cards[1].offsetLeft - cards[0].offsetLeft : quoteTrack.clientWidth;
  }
  function visibleCount() {
    return Math.max(1, Math.round(quoteTrack.clientWidth / stepWidth()));
  }
  function updateCount() {
    const max = Math.max(0, cards.length - visibleCount());
    index = Math.min(max, Math.max(0, Math.round(quoteTrack.scrollLeft / stepWidth())));
    if (count) count.textContent = `${index + 1}–${Math.min(cards.length, index + visibleCount())} / ${cards.length}`;
    const controls = carousel.querySelector(".quote-controls");
    if (controls) controls.hidden = max === 0;
  }
  function move(direction) {
    const max = Math.max(0, cards.length - visibleCount());
    const next = index + direction;
    index = next > max ? 0 : next < 0 ? max : next;
    quoteTrack.scrollTo({ left: index * stepWidth(), behavior: reducedMotion.matches ? "instant" : "smooth" });
  }
  function stop() { clearInterval(timer); }
  function start() {
    stop();
    if (cards.length > visibleCount() && !reducedMotion.matches && !document.hidden && !document.documentElement.classList.contains("a11y-reduce-motion")) {
      timer = setInterval(() => move(1), 5500);
    }
  }
  carousel.querySelector("[data-quote-prev]")?.addEventListener("click", () => move(-1));
  carousel.querySelector("[data-quote-next]")?.addEventListener("click", () => move(1));
  quoteTrack.addEventListener("scroll", updateCount, { passive: true });
  carousel.addEventListener("mouseenter", stop);
  carousel.addEventListener("mouseleave", start);
  window.addEventListener("resize", updateCount);
  updateCount();
  start();
}

/* Gallery lightbox modal */
const lightbox = document.querySelector("#gallery-lightbox");
if (lightbox) {
  const img = lightbox.querySelector("img");
  const closeBtn = lightbox.querySelector(".lightbox-close");
  let lastTrigger = null;
  function closeLightbox() {
    lightbox.hidden = true;
    img.src = "";
    lastTrigger?.focus();
  }
  document.querySelectorAll("[data-lightbox-src]").forEach(btn => {
    btn.addEventListener("click", () => {
      lastTrigger = btn;
      img.src = btn.dataset.lightboxSrc;
      lightbox.hidden = false;
      closeBtn.focus();
    });
  });
  closeBtn.addEventListener("click", closeLightbox);
  lightbox.addEventListener("click", e => { if (e.target === lightbox) closeLightbox(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !lightbox.hidden) closeLightbox(); });
}

/* Animated stat counters & subtle scroll reveal */
const prefersReduced = matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.classList.contains("a11y-reduce-motion");
if ("IntersectionObserver" in window && !prefersReduced) {
  document.documentElement.classList.add("reveal-ready");
  const revealObserver = new IntersectionObserver(entries => entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    entry.target.classList.add("is-visible");
    revealObserver.unobserve(entry.target);
  }), { threshold: 0.12 });
  document.querySelectorAll(".reveal").forEach(el => revealObserver.observe(el));

  const countObserver = new IntersectionObserver(entries => entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    const element = entry.target, target = Number(element.dataset.value);
    const start = performance.now();
    function tick(now) {
      const progress = Math.min((now - start) / 900, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = Math.round(target * eased);
      if (progress < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
    countObserver.unobserve(element);
  }), { threshold: 0.3 });
  document.querySelectorAll("[data-value]").forEach(el => countObserver.observe(el));
}
