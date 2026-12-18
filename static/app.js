(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const audio = $("audio");
  const els = {
    health: $("health"), error: $("error"), title: $("track-title"),
    current: $("current-time"), duration: $("duration"), seek: $("seek"),
    prev: $("prev"), playpause: $("playpause"), stop: $("stop"),
    next: $("next"), shuffle: $("shuffle"), mute: $("mute"),
    volume: $("volume"), volumeLabel: $("volume-label"),
    playlist: $("playlist"), count: $("track-count"), empty: $("empty"),
    form: $("add-form"), url: $("url-input"),
  };

  let snapshot = { playlist: [], current_id: null, playing: false,
                   volume: 80, mute: false, shuffle: false };
  let loadedId = null;
  let draggingSeek = false;
  let draggingVolume = false;

  function fmt(seconds) {
    if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
    const s = Math.floor(seconds);
    const m = Math.floor(s / 60);
    return `${m}:${String(s % 60).padStart(2, "0")}`;
  }

  function showError(message) {
    els.error.textContent = message || "";
    els.error.classList.toggle("hidden", !message);
  }

  async function api(path, options = {}) {
    try {
      const res = await fetch(path, {
        headers: { "Content-Type": "application/json" },
        ...options,
      });
      let body = {};
      try { body = await res.json(); } catch (_) { body = {}; }
      if (!res.ok) throw new Error(body.message || `Request failed (${res.status})`);
      showError("");
      return body;
    } catch (err) {
      showError(err.message || String(err));
      throw err;
    }
  }

  function currentTrack() {
    return snapshot.playlist.find((t) => t.id === snapshot.current_id) || null;
  }

  function renderPlaylist() {
    els.playlist.replaceChildren();
    const tracks = snapshot.playlist;
    els.count.textContent = `${tracks.length} ${tracks.length === 1 ? "track" : "tracks"}`;
    els.empty.classList.toggle("hidden", tracks.length > 0);

    for (const track of tracks) {
      const li = document.createElement("li");
      li.className = "flex items-center gap-3 px-3 py-2.5 text-sm transition-colors";
      if (track.id === snapshot.current_id) li.classList.add("bg-emerald-950/40");

      const main = document.createElement("button");
      main.type = "button";
      main.className = "min-w-0 flex-1 text-left";
      const title = document.createElement("p");
      title.className = "truncate font-medium text-slate-200";
      title.textContent = track.title || track.url;
      const meta = document.createElement("p");
      meta.className = "truncate text-xs text-slate-500";
      meta.textContent = [track.extractor, track.duration ? fmt(track.duration) : null]
        .filter(Boolean).join(" · ");
      main.append(title, meta);
      main.addEventListener("click", async () => {
        try { apply(await api(`/api/playlist/${track.id}/select`, { method: "POST" })); }
        catch (_) {}
      });

      const remove = document.createElement("button");
      remove.type = "button";
      remove.title = "Remove track";
      remove.className = "ctrl h-8 min-w-8 px-2 text-xs";
      remove.textContent = "✕";
      remove.addEventListener("click", async () => {
        try { apply(await api(`/api/playlist/${track.id}`, { method: "DELETE" })); }
        catch (_) {}
      });

      li.append(main, remove);
      els.playlist.append(li);
    }
  }

  function renderControls() {
    const track = currentTrack();
    els.title.textContent = track ? track.title : "Nothing selected";
    els.duration.textContent = fmt(track && track.duration ? track.duration : audio.duration);
    els.playpause.textContent = snapshot.playing ? "⏸" : "▶";
    els.shuffle.classList.toggle("active", snapshot.shuffle);
    els.mute.classList.toggle("active", snapshot.mute);
    els.mute.textContent = snapshot.mute ? "🔇" : "🔊";
    if (!draggingVolume) {
      els.volume.value = String(snapshot.volume);
      els.volumeLabel.textContent = String(snapshot.volume);
    }
    audio.volume = snapshot.volume / 100;
    audio.muted = snapshot.mute;

    const disabled = !snapshot.current_id;
    for (const b of [els.playpause, els.stop, els.prev, els.next]) b.disabled = disabled;

    if (snapshot.current_id !== loadedId) {
      loadedId = snapshot.current_id;
      audio.pause();
      audio.src = loadedId ? `/api/stream/${encodeURIComponent(loadedId)}` : "";
      audio.load();
    }
    if (snapshot.playing && audio.paused) audio.play().catch(() => {});
    if (!snapshot.playing && !audio.paused) audio.pause();
    updateMediaSession(track);
  }

  function apply(next) {
    snapshot = next;
    renderPlaylist();
    renderControls();
  }

  function updateMediaSession(track) {
    if (!("mediaSession" in navigator) || !track) return;
    navigator.mediaSession.metadata = new MediaMetadata({
      title: track.title || "Web Radio",
      artist: track.extractor || "yt-dlp",
      album: "Web Radio",
      artwork: track.thumbnail ? [{ src: `/api/artwork/${track.id}`, sizes: "512x512" }] : [],
    });
  }

  els.form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const url = els.url.value.trim();
    if (!url) return;
    const button = els.form.querySelector("button[type=submit]");
    button.disabled = true;
    try {
      await api("/api/playlist", { method: "POST", body: JSON.stringify({ url }) });
      els.url.value = "";
      apply(await api("/api/status"));
    } catch (_) {} finally { button.disabled = false; }
  });

  els.playpause.addEventListener("click", async () => {
    try { apply(await api(snapshot.playing ? "/api/pause" : "/api/play", { method: "POST" })); }
    catch (_) {}
  });
  els.stop.addEventListener("click", async () => {
    audio.pause();
    try { apply(await api("/api/stop", { method: "POST" })); } catch (_) {}
  });
  els.prev.addEventListener("click", async () => {
    try { apply(await api("/api/previous", { method: "POST" })); } catch (_) {}
  });
  els.next.addEventListener("click", async () => {
    try { apply(await api("/api/next", { method: "POST" })); } catch (_) {}
  });
  els.shuffle.addEventListener("click", async () => {
    try { apply(await api("/api/shuffle", { method: "POST", body: JSON.stringify({ enabled: !snapshot.shuffle }) })); }
    catch (_) {}
  });
  els.mute.addEventListener("click", async () => {
    try { apply(await api("/api/mute", { method: "POST", body: JSON.stringify({ mute: !snapshot.mute }) })); }
    catch (_) {}
  });

  els.volume.addEventListener("input", () => {
    draggingVolume = true;
    els.volumeLabel.textContent = els.volume.value;
    audio.volume = Number(els.volume.value) / 100;
  });
  els.volume.addEventListener("change", async () => {
    draggingVolume = false;
    try { apply(await api("/api/volume", { method: "PUT", body: JSON.stringify({ value: Number(els.volume.value) }) })); }
    catch (_) {}
  });

  els.seek.addEventListener("input", () => { draggingSeek = true; });
  els.seek.addEventListener("change", () => {
    const track = currentTrack();
    const total = track && track.duration ? track.duration : audio.duration;
    if (Number.isFinite(total) && total > 0) audio.currentTime = (Number(els.seek.value) / 1000) * total;
    draggingSeek = false;
  });

  audio.addEventListener("timeupdate", () => {
    if (draggingSeek) return;
    const total = audio.duration || (currentTrack() && currentTrack().duration) || 0;
    els.seek.value = total > 0 ? String(Math.min(1000, Math.round((audio.currentTime / total) * 1000))) : "0";
    els.current.textContent = fmt(audio.currentTime);
  });
  audio.addEventListener("ended", async () => {
    try { apply(await api("/api/next", { method: "POST" })); } catch (_) {}
  });
  audio.addEventListener("error", () => {
    showError("Stream failed. The source may be unavailable or blocked from this host.");
  });

  if ("mediaSession" in navigator) {
    const actions = [
      ["play", () => api("/api/play", { method: "POST" }).then(apply)],
      ["pause", () => api("/api/pause", { method: "POST" }).then(apply)],
      ["previoustrack", () => api("/api/previous", { method: "POST" }).then(apply)],
      ["nexttrack", () => api("/api/next", { method: "POST" }).then(apply)],
      ["stop", () => api("/api/stop", { method: "POST" }).then(apply)],
    ];
    for (const [action, handler] of actions) {
      try { navigator.mediaSession.setActionHandler(action, handler); } catch (_) {}
    }
  }

  async function poll() {
    try {
      const res = await fetch("/api/health");
      els.health.textContent = res.ok ? "● online" : "● offline";
      els.health.className = res.ok
        ? "rounded-full bg-emerald-950 px-3 py-1 text-xs text-emerald-300"
        : "rounded-full bg-rose-950 px-3 py-1 text-xs text-rose-300";
    } catch (_) {
      els.health.textContent = "● offline";
    }
    try { apply(await api("/api/status")); } catch (_) {}
  }

  apply(snapshot);
  poll();
  setInterval(poll, Number(window.RADIO_POLL_INTERVAL) || 4000);
})();
