document.addEventListener("DOMContentLoaded", () => {
  if (localStorage.theme === "dark") document.body.classList.add("dark");
  const $ = (s) => document.querySelector(s),
    modal = $("#modal");
  if (window.lucide) lucide.createIcons();
  if ($(".theme")) $(".theme").onclick = () =>
    (localStorage.theme = document.body.classList.toggle("dark")
      ? "dark"
      : "light");
  if ($("#eye"))
    $("#eye").onclick = () => {
      let p = $("#password");
      p.type = p.type === "password" ? "text" : "password";
    };
  if ($("#menu"))
    $("#menu").onclick = () => document.body.classList.toggle("open");
  if ($("#sidebarCollapse")) {
    const saved = localStorage.sidebar === "collapsed";
    if (saved) document.body.classList.add("sidebar-collapsed");
    $("#sidebarCollapse").onclick = () => {
      const collapsed = document.body.classList.toggle("sidebar-collapsed");
      localStorage.sidebar = collapsed ? "collapsed" : "expanded";
    };
  } else if (localStorage.sidebar === "collapsed") {
    document.body.classList.add("sidebar-collapsed");
  }
  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      const input = document.querySelector(".global-search input");
      if (input) input.focus();
    }
  });
  document.addEventListener("submit", (e) => {
    if (e.target.dataset.confirm && !confirm(e.target.dataset.confirm))
      return e.preventDefault();
    document.body.classList.add("loading");
    const submit = e.target.querySelector('[type="submit"], button.wide');
    if (submit) {
      submit.disabled = true;
      submit.dataset.originalText = submit.innerHTML;
      submit.innerHTML = "Signing in…";
    }
  });
  window.onpageshow = () => document.body.classList.remove("loading");
  document.querySelectorAll(".edit").forEach(
    (a) =>
      (a.onclick = async (e) => {
        e.preventDefault();
        try {
          const res = await fetch(a.href),
            doc = new DOMParser().parseFromString(
              await res.text(),
              "text/html",
            );
          if (!doc.querySelector(".editor")) throw Error();
          modal.replaceChildren(doc.querySelector(".editor"));
          modal.querySelector(".cancel").onclick = (e) => {
            e.preventDefault();
            modal.close();
          };
          modal.showModal();
        } catch {
          location.href = a.href;
        }
      }),
  );
  document.querySelectorAll(".qr").forEach(
    (a) =>
      (a.onclick = (e) => {
        e.preventDefault();
        modal.innerHTML = '<button>Close</button><br><img alt="Book QR">';
        modal.querySelector("img").src = a.href;
        modal.querySelector("button").onclick = () => modal.close();
        modal.showModal();
      }),
  );
  if ($("#scan"))
    $("#scan").onclick = async () => {
      modal.innerHTML =
        "<button>Close</button><p>Point your camera at a Smart Campus book code.</p><video playsinline muted></video>";
      modal.querySelector("button").onclick = () => modal.close();
      modal.showModal();
      const video = modal.querySelector("video"),
        canvas = document.createElement("canvas"),
        ctx = canvas.getContext("2d", { willReadFrequently: true });
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "environment" },
        });
        const stop = () => stream.getTracks().forEach((t) => t.stop());
        if (!modal.open) return stop();
        modal.onclose = stop;
        video.srcObject = stream;
        await video.play();
        function frame() {
          if (!modal.open || !video.isConnected) return;
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
          ctx.drawImage(video, 0, 0);
          const code = jsQR(
            ctx.getImageData(0, 0, canvas.width, canvas.height).data,
            canvas.width,
            canvas.height,
          );
          if (code && /^SMARTCAMPUS:\d+$/.test(code.data)) {
            stop();
            const id = code.data.split(":")[1];
            modal.innerHTML =
              "<button>Close</button><h2>Book #" +
              id +
              '</h2><div class="tools"><a href="/data/books/?book=' +
              id +
              '">View book</a><a href="/data/requests/?status=Pending&book=' +
              id +
              '">Issue</a><a href="/data/issues/?book=' +
              id +
              '">Return</a></div>';
            modal.querySelector("button").onclick = () => modal.close();
            return;
          }
          setTimeout(frame, 220);
        }
        frame();
      } catch {
        modal.querySelector("p").textContent =
          "Camera unavailable. Allow camera access over HTTPS or localhost, or search by book ID.";
      }
    };
  if ($("#charts"))
    JSON.parse($("#charts").textContent).forEach((c, i) => {
      const colors = [
        "#3164ee",
        "#12b5aa",
        "#ffb551",
        "#8977ed",
        "#f17c87",
        "#3bb9ed",
      ];
      new Chart(document.querySelectorAll("canvas")[i], {
        type: c.kind,
        data: {
          labels: c.labels,
          datasets: [
            {
              label: c.title,
              data: c.values,
              backgroundColor: c.kind === "doughnut" ? colors : "#4477f6",
              borderColor: c.kind === "line" ? colors[0] : "transparent",
              borderRadius: 5,
              tension: 0.35,
            },
          ],
        },
        options: {
          maintainAspectRatio: false,
          plugins: {
            legend: { display: c.kind === "doughnut", position: "right" },
          },
          scales: c.kind === "doughnut" ? {} : { y: { beginAtZero: true } },
        },
      });
    });
});
