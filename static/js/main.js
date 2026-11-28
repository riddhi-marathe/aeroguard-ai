const locationForm = document.querySelector("#location-form");
const plannerForm = document.querySelector("#planner-form");
const chatForm = document.querySelector("#chat-form");
const locationInput = document.querySelector("#location-input");
const locationKey = "aeroguard.location";
let activeLocation = localStorage.getItem(locationKey) || "";
let lastConditions = null;

function showStatus(element, message, isError = false) {
  if (!element) return;
  element.textContent = message;
  element.classList.toggle("error-text", isError);
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.error || "Something went wrong. Please try again.");
  return payload;
}

function setLoading(button, isLoading) {
  button.disabled = isLoading;
}

function updateReading(data) {
  lastConditions = data;
  const label = document.querySelector("#global-air-label");
  if (label) label.textContent = `${data.category} · AQI ${data.aqi}`;
  const reading = document.querySelector("#aqi-reading");
  if (reading) reading.hidden = false;
  const pollutantRow = document.querySelector("#pollutant-row");
  if (pollutantRow) pollutantRow.hidden = false;
  const values = {
    "#aqi-number": data.aqi,
    "#aqi-category": data.category,
    "#aqi-location": data.location,
    "#pm25-value": data.pm25 ?? "—",
    "#pm10-value": data.pm10 ?? "—",
    "#aqi-source": data.source,
  };
  for (const [selector, value] of Object.entries(values)) {
    const element = document.querySelector(selector);
    if (element) element.textContent = value;
  }
  const empty = document.querySelector("#dashboard-empty");
  if (empty) empty.hidden = true;
}

async function loadAirQuality(location, button = null) {
  const status = document.querySelector("#global-air-label");
  if (button) setLoading(button, true);
  showStatus(status, `Checking air near ${location}…`);
  try {
    const data = await requestJson(`/api/air-quality?location=${encodeURIComponent(location)}`);
    activeLocation = location;
    localStorage.setItem(locationKey, location);
    updateReading(data);
    const city = document.querySelector("#community-city");
    if (city && !city.value) {
      city.value = location;
      city.dispatchEvent(new Event("change"));
    }
    showStatus(status, `${data.category} · AQI ${data.aqi}`);
    if (locationInput) locationInput.value = location;
  } catch (error) {
    showStatus(status, error.message, true);
    const label = document.querySelector("#global-air-label");
    if (label) label.textContent = "Reading unavailable";
  } finally {
    if (button) setLoading(button, false);
  }
}

if (locationForm) {
  locationForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const location = locationInput.value.trim();
    if (!location) return;
    await loadAirQuality(location, locationForm.querySelector("button"));
  });
}

if (activeLocation && locationInput) {
  locationInput.value = activeLocation;
  const city = document.querySelector("#community-city");
  if (city) city.value = activeLocation;
  loadAirQuality(activeLocation);
}

if (plannerForm) {
  plannerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const result = document.querySelector("#plan-result");
    const button = plannerForm.querySelector("button");
    if (!activeLocation) {
      result.replaceChildren(makePlanMessage("Add a location first", "Set a city in the header to shape your plan."));
      locationInput?.focus();
      return;
    }
    const payload = {
      location: activeLocation,
      commute: document.querySelector("#commute-input").value,
      outdoor_time: document.querySelector("#outdoor-input").value,
      household: [...plannerForm.querySelectorAll('input[name="household"]:checked')].map((item) => item.value),
    };
    const original = button.innerHTML;
    setLoading(button, true);
    button.textContent = "Putting your plan together…";
    try {
      const data = await requestJson("/api/advice", { method: "POST", body: JSON.stringify(payload) });
      const wrapper = document.createElement("div");
      wrapper.className = "plan-content";
      const heading = document.createElement("h3");
      heading.textContent = `Your plan · AQI ${data.conditions.aqi}`;
      const text = document.createElement("p");
      text.textContent = data.advice;
      wrapper.append(heading, text);
      result.replaceChildren(wrapper);
    } catch (error) {
      result.replaceChildren(makePlanMessage("Plan unavailable", error.message));
    } finally {
      button.innerHTML = original;
      setLoading(button, false);
    }
  });
}

function makePlanMessage(title, message) {
  const wrapper = document.createElement("div");
  wrapper.className = "result-placeholder";
  const heading = document.createElement("p");
  heading.textContent = title;
  const detail = document.createElement("small");
  detail.textContent = message;
  wrapper.append(heading, detail);
  return wrapper;
}

if (chatForm) {
  chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = document.querySelector("#chat-input");
    const status = document.querySelector("#chat-status");
    const button = chatForm.querySelector("button");
    const message = input.value.trim();
    if (!message) return;
    addMessage(message, "user-message");
    input.value = "";
    setLoading(button, true);
    showStatus(status, "AeroGuard is thinking…");
    try {
      const data = await requestJson("/api/chat", {
        method: "POST",
        body: JSON.stringify({ message, location: activeLocation }),
      });
      addMessage(data.answer, "assistant-message");
      showStatus(status, "");
    } catch (error) {
      addMessage(error.message, "assistant-message");
      showStatus(status, "The reply could not be generated.", true);
    } finally {
      setLoading(button, false);
    }
  });
}

function addMessage(text, className) {
  const item = document.createElement("div");
  item.className = `message ${className}`;
  item.textContent = text;
  const messages = document.querySelector("#chat-messages");
  messages.append(item);
  messages.scrollTop = messages.scrollHeight;
}

const impactForm = document.querySelector("#impact-form");
if (impactForm) {
  const distance = document.querySelector("#commute-distance");
  const days = document.querySelector("#carpool-days");
  const transit = document.querySelector("#transit-toggle");
  const recalculate = () => {
    const km = Number(distance.value) || 0;
    const weeklyTrips = Math.min(7, (Number(days.value) || 0) + (transit.checked ? 1 : 0));
    const monthlyKm = km * 2 * weeklyTrips * 4.33;
    const estimate = {
      co2_kg: monthlyKm * 0.18,
      money_inr: monthlyKm * 8,
      pm25_grams: monthlyKm * 0.015,
    };
    document.querySelector("#distance-output").textContent = `${km} km`;
    document.querySelector("#carpool-output").textContent = `${days.value} ${days.value === "1" ? "day" : "days"}`;
    document.querySelector("#impact-co2").textContent = `${estimate.co2_kg.toFixed(1)} kg`;
    document.querySelector("#impact-money").textContent = `₹${Math.round(estimate.money_inr).toLocaleString("en-IN")}`;
    document.querySelector("#impact-pm25").textContent = `${estimate.pm25_grams.toFixed(2)} g`;
    return estimate;
  };
  impactForm.addEventListener("input", recalculate);
  recalculate();
  document.querySelector("#explain-impact").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    const output = document.querySelector("#impact-explanation");
    setLoading(button, true);
    showStatus(output, "Preparing a plain-language comparison…");
    try {
      const data = await requestJson("/api/impact-explanation", {
        method: "POST",
        body: JSON.stringify(recalculate()),
      });
      showStatus(output, data.explanation);
    } catch (error) {
      showStatus(output, error.message, true);
    } finally {
      setLoading(button, false);
    }
  });
}

const communityForm = document.querySelector("#community-form");
if (communityForm) {
  const cityInput = document.querySelector("#community-city");
  const messageInput = document.querySelector("#community-message");
  const feed = document.querySelector("#community-feed");
  const pledgedKey = "aeroguard.pledged-posts";
  const getPledgedIds = () => JSON.parse(localStorage.getItem(pledgedKey) || "[]");

  async function loadCommunity() {
    const city = cityInput.value.trim();
    if (!city) return;
    document.querySelector("#feed-city-title").textContent = `${city} board`;
    feed.replaceChildren(makePlanMessage("Loading neighborhood posts", ""));
    try {
      const data = await requestJson(`/api/community?city=${encodeURIComponent(city)}`);
      renderCommunityPosts(data.posts);
    } catch (error) {
      feed.replaceChildren(makePlanMessage("Board unavailable", error.message));
    }
  }

  function renderCommunityPosts(posts) {
    feed.replaceChildren();
    if (!posts.length) {
      feed.append(makePlanMessage("No posts in this area yet", "Start with a useful local alert or a small shared pledge."));
      return;
    }
    const pledged = getPledgedIds();
    for (const post of posts) {
      const article = document.createElement("article");
      article.className = "community-post";
      const meta = document.createElement("div");
      meta.className = "post-meta";
      const type = document.createElement("span");
      type.className = `post-type post-type-${post.kind}`;
      type.textContent = post.kind === "alert" ? "LOCAL ALERT" : "COMMUNITY PLEDGE";
      const author = document.createElement("span");
      author.textContent = post.author;
      meta.append(type, author);
      const message = document.createElement("p");
      message.textContent = post.message;
      const footer = document.createElement("div");
      footer.className = "post-footer";
      const date = document.createElement("time");
      date.textContent = new Date(`${post.created_at.replace(" ", "T")}Z`).toLocaleString();
      footer.append(date);
      if (post.kind === "pledge") {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "pledge-button";
        button.textContent = pledged.includes(post.id) ? `Pledged · ${post.pledge_count}` : `Join pledge · ${post.pledge_count}`;
        button.disabled = pledged.includes(post.id);
        button.addEventListener("click", async () => {
          button.disabled = true;
          try {
            await requestJson(`/api/community/${post.id}/pledge`, { method: "POST", body: "{}" });
            localStorage.setItem(pledgedKey, JSON.stringify([...getPledgedIds(), post.id]));
            await loadCommunity();
          } catch (error) {
            showStatus(document.querySelector("#community-status"), error.message, true);
            button.disabled = false;
          }
        });
        footer.append(button);
      }
      article.append(meta, message, footer);
      feed.append(article);
    }
  }

  communityForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = communityForm.querySelector("button[type='submit']");
    const payload = {
      city: cityInput.value.trim(),
      author: document.querySelector("#community-author").value.trim(),
      kind: communityForm.querySelector('input[name="post-kind"]:checked').value,
      message: messageInput.value.trim(),
    };
    setLoading(button, true);
    try {
      await requestJson("/api/community", { method: "POST", body: JSON.stringify(payload) });
      messageInput.value = "";
      document.querySelector("#message-count").textContent = "0";
      showStatus(document.querySelector("#community-status"), "Posted to your neighborhood board.");
      await loadCommunity();
    } catch (error) {
      showStatus(document.querySelector("#community-status"), error.message, true);
    } finally {
      setLoading(button, false);
    }
  });

  messageInput.addEventListener("input", () => {
    document.querySelector("#message-count").textContent = messageInput.value.length;
  });
  document.querySelector("#refresh-community").addEventListener("click", loadCommunity);
  cityInput.addEventListener("change", loadCommunity);
  if (activeLocation) cityInput.value = activeLocation;
  if (cityInput.value) loadCommunity();
}

document.querySelector("#today-label").textContent = new Intl.DateTimeFormat(undefined, {
  weekday: "long", month: "long", day: "numeric",
}).format(new Date()).toUpperCase();