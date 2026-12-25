import apiClient from "../api/client";

export const blockchainService = {
  async verifyChain() {
    const { data } = await apiClient.get("/verify-chain");
    return data;
  },
  async listBlocks(offset = 0, limit = 25) {
    const { data } = await apiClient.get("/blockchain/blocks", {
      params: { offset, limit },
    });
    return data;
  },
};
