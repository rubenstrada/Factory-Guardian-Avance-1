const streamlitUrl = "https://factory-guardian-rubenstrada.streamlit.app/";

export default {
  fetch() {
    return new Response(null, {
      status: 302,
      headers: { Location: streamlitUrl, "Cache-Control": "no-store" },
    });
  },
};
