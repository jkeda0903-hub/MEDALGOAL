function checkSchoolName(raw) {
  const name = raw.trim();
  if (!name) return null;

  const fullSuffixes = ["초등학교", "중학교", "고등학교", "특수학교"];
  if (fullSuffixes.some((suf) => name.endsWith(suf))) {
    return { level: "ok", message: `"${name}" — 정식 명칭으로 확인되었습니다.` };
  }

  const shortMap = { "초": "등학교", "중": "학교", "고": "등학교" };
  const lastChar = name.slice(-1);
  if (shortMap[lastChar]) {
    const suggestion = name + shortMap[lastChar];
    return {
      level: "warn",
      message: `"${name}"(으)로 입력하셨습니다. "${suggestion}"(정식 명칭)로 입력해주세요.`,
      suggestion,
    };
  }

  return {
    level: "warn",
    message: `학교의 정식 명칭(풀네임)으로 입력해주세요. 예) 강원초 → 강원초등학교`,
  };
}

document.addEventListener("DOMContentLoaded", () => {
  const schoolInput = document.getElementById("school_name");
  const hintBox = document.getElementById("school-hint");
  const form = document.getElementById("entry-form");
  const submitBtn = document.getElementById("submit-btn");
  const resultMsg = document.getElementById("result-msg");

  let lastCheck = null;

  function renderHint() {
    const result = checkSchoolName(schoolInput.value);
    lastCheck = result;
    if (!result) {
      hintBox.className = "hint";
      hintBox.textContent = "";
      return;
    }
    hintBox.className = `hint show ${result.level}`;
    hintBox.textContent = result.message;
  }

  schoolInput.addEventListener("input", renderHint);
  schoolInput.addEventListener("blur", renderHint);

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    resultMsg.className = "msg";

    const payload = {
      sport: document.getElementById("sport").value,
      division: document.getElementById("division").value,
      rank: document.getElementById("rank").value,
      school_name: schoolInput.value.trim(),
      submitted_by: document.getElementById("submitted_by").value.trim(),
    };

    if (!payload.sport || !payload.division || !payload.rank || !payload.school_name) {
      resultMsg.className = "msg show err";
      resultMsg.textContent = "모든 필수 항목을 입력해주세요.";
      return;
    }

    if (lastCheck && lastCheck.level === "warn" && lastCheck.suggestion) {
      const proceed = confirm(
        `${lastCheck.message}\n\n입력하신 그대로("${payload.school_name}") 제출하시겠습니까?`
      );
      if (!proceed) {
        schoolInput.focus();
        return;
      }
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "처리 중...";

    try {
      const res = await fetch("/api/submit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();

      if (!res.ok || !data.ok) {
        resultMsg.className = "msg show err";
        resultMsg.textContent = data.error || "제출 중 오류가 발생했습니다.";
      } else if (data.warning) {
        resultMsg.className = "msg show warn";
        resultMsg.textContent = "제출 완료 (알림): " + data.warning;
        form.reset();
        hintBox.className = "hint";
      } else {
        resultMsg.className = "msg show ok";
        resultMsg.textContent = `제출이 완료되었습니다. (${payload.sport} / ${payload.division} / ${payload.rank} → ${payload.school_name})`;
        form.reset();
        hintBox.className = "hint";
      }
    } catch (err) {
      resultMsg.className = "msg show err";
      resultMsg.textContent = "네트워크 오류로 제출하지 못했습니다. 다시 시도해주세요.";
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "입상학교 입력";
    }
  });
});
