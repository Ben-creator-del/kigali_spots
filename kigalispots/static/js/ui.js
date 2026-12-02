(function () {
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("kigalispots-theme");
  if (savedTheme) root.dataset.theme = savedTheme;

  const loader = document.querySelector(".page-loader");
  window.addEventListener("load", function () {
    if (loader) window.setTimeout(() => loader.classList.add("is-hidden"), 180);
  });

  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const theme = root.dataset.theme === "light" ? "dark" : "light";
      root.dataset.theme = theme;
      localStorage.setItem("kigalispots-theme", theme);
      button.setAttribute("aria-label", theme === "light" ? "Use dark theme" : "Use light theme");
    });
  });

  const menuButton = document.getElementById("mobile-menu-button");
  const mobileMenu = document.getElementById("mobile-menu");
  if (menuButton && mobileMenu) {
    menuButton.addEventListener("click", () => {
      const open = menuButton.getAttribute("aria-expanded") !== "true";
      menuButton.setAttribute("aria-expanded", String(open));
      mobileMenu.hidden = !open;
      menuButton.classList.toggle("is-open", open);
    });
  }

  const revealObserver = "IntersectionObserver" in window
    ? new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            revealObserver.unobserve(entry.target);
          }
        });
      }, { threshold: .12 })
    : null;

  document.querySelectorAll(".reveal").forEach((element) => {
    if (revealObserver) revealObserver.observe(element);
    else element.classList.add("is-visible");
  });

  if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.querySelectorAll("[data-tilt]").forEach((card) => {
      card.addEventListener("pointermove", (event) => {
        const rect = card.getBoundingClientRect();
        const x = (event.clientX - rect.left) / rect.width - .5;
        const y = (event.clientY - rect.top) / rect.height - .5;
        card.style.transform = `perspective(900px) rotateX(${y * -3}deg) rotateY(${x * 4}deg) translateY(-4px)`;
      });
      card.addEventListener("pointerleave", () => {
        card.style.transform = "";
      });
    });
  }

  document.querySelectorAll(".fresh-strip").forEach((track) => {
    let dragging = false;
    let moved = false;
    let suppressClickUntil = 0;
    let startX = 0;
    let startScroll = 0;
    track.querySelectorAll("a, img").forEach((item) => item.setAttribute("draggable", "false"));
    track.addEventListener("dragstart", (event) => event.preventDefault(), true);
    track.addEventListener("pointerdown", (event) => {
      if (event.pointerType === "mouse" && event.button !== 0) return;
      dragging = true;
      moved = false;
      suppressClickUntil = 0;
      startX = event.clientX;
      startScroll = track.scrollLeft;
      track.setPointerCapture(event.pointerId);
      track.classList.add("is-dragging");
    });
    track.addEventListener("pointermove", (event) => {
      if (!dragging) return;
      const distance = event.clientX - startX;
      if (Math.abs(distance) > 5) moved = true;
      if (!moved) return;
      event.preventDefault();
      track.scrollLeft = startScroll - distance;
    });
    const stopDragging = () => {
      dragging = false;
      track.classList.remove("is-dragging");
      if (moved) {
        suppressClickUntil = Date.now() + 500;
      }
    };
    track.addEventListener("pointerup", stopDragging);
    track.addEventListener("pointercancel", stopDragging);
    track.addEventListener("click", (event) => {
      if (!suppressClickUntil || Date.now() > suppressClickUntil) {
        suppressClickUntil = 0;
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      suppressClickUntil = 0;
    }, true);
    track.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      track.scrollBy({
        left: (event.key === "ArrowRight" ? 1 : -1) * track.clientWidth * 0.8,
        behavior: "smooth",
      });
    });
  });

  const discoverForm = document.getElementById("discover-form");
  const results = document.getElementById("results");
  if (discoverForm && results) {
    let amenityRequest;
    const submitDiscover = () => {
      if (amenityRequest) amenityRequest.abort();
      const controller = new AbortController();
      amenityRequest = controller;
      const params = new URLSearchParams(new FormData(discoverForm));
      const url = `${discoverForm.action}?${params.toString()}`;
      results.setAttribute("aria-busy", "true");
      fetch(url, {
        headers: { "HX-Request": "true", "X-Requested-With": "XMLHttpRequest" },
        signal: controller.signal,
      })
        .then((response) => response.ok ? response.text() : Promise.reject())
        .then((html) => {
          results.innerHTML = html;
          history.replaceState({}, "", url);
        })
        .catch((error) => {
          if (error && error.name !== "AbortError") window.location.assign(url);
        })
        .finally(() => results.removeAttribute("aria-busy"));
    };

    discoverForm.querySelectorAll('input[name="amenity"], input[name="intent"], select[name="zone"], select[name="category"], select[name="sort"], select[name="price_level"], select[name="rating_min"]').forEach((control) => {
      control.addEventListener("change", () => {
        if (control.name === "amenity") {
          const label = control.closest(".amenity-filter-option");
          if (label) label.classList.toggle("is-selected", control.checked);
        }
        submitDiscover();
      });
    });

    const locationButton = discoverForm.querySelector("[data-use-location]");
    const locationStatus = discoverForm.querySelector("[data-location-status]");
    if (locationButton && locationStatus) {
      locationButton.addEventListener("click", () => {
        if (!navigator.geolocation) {
          locationStatus.textContent = "Location search is not supported by this browser.";
          return;
        }
        locationButton.disabled = true;
        locationStatus.textContent = "Getting your location…";
        navigator.geolocation.getCurrentPosition(
          (position) => {
            discoverForm.elements.namedItem("near_lat").value = position.coords.latitude.toFixed(6);
            discoverForm.elements.namedItem("near_lng").value = position.coords.longitude.toFixed(6);
            discoverForm.elements.namedItem("sort").value = "nearest";
            locationStatus.textContent = "Showing places within the selected radius.";
            locationButton.disabled = false;
            submitDiscover();
          },
          (error) => {
            locationStatus.textContent = error.code === 1
              ? "Location permission was denied. You can still browse places normally."
              : "Could not read your location. Please try again.";
            locationButton.disabled = false;
          },
          { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 },
        );
      });
    }
  }

  document.querySelectorAll(".flash-message").forEach((message) => {
    window.setTimeout(() => {
      message.style.opacity = "0";
      message.style.transform = "translateY(-8px)";
      window.setTimeout(() => message.remove(), 300);
    }, 6000);
  });
})();
