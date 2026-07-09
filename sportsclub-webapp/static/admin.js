document.addEventListener("DOMContentLoaded", () => {
  const syncBtn = document.getElementById("sync-btn");
  if (syncBtn) {
    syncBtn.addEventListener("click", async () => {
      syncBtn.disabled = true;
      syncBtn.textContent = "동기화 중...";
      try {
        const res = await fetch("/admin/sync", { method: "POST" });
        const data = await res.json();
        if (data.ok) {
          alert(`동기화 완료: ${data.synced}건 반영, ${data.remaining}건 대기 중`);
          location.reload();
        } else {
          alert("동기화 중 오류가 발생했습니다.");
        }
      } catch (e) {
        alert("네트워크 오류로 동기화하지 못했습니다.");
      } finally {
        syncBtn.disabled = false;
        syncBtn.textContent = "지금 엑셀에 동기화";
      }
    });
  }

  const filterSport = document.getElementById("filter-sport");
  const filterDivision = document.getElementById("filter-division");
  const rows = document.querySelectorAll("#data-table tbody tr");

  function applyFilter() {
    const sportQuery = filterSport.value.trim();
    const divisionQuery = filterDivision.value;
    rows.forEach((row) => {
      const sportMatch = !sportQuery || row.dataset.sport.includes(sportQuery);
      const divisionMatch = !divisionQuery || row.dataset.division === divisionQuery;
      row.style.display = sportMatch && divisionMatch ? "" : "none";
    });
  }

  filterSport.addEventListener("input", applyFilter);
  filterDivision.addEventListener("change", applyFilter);
});
