# Cloudflare Workers AI — account_id meselesi

**Soru:** Yalnız `Account → Workers AI → Read` izni olan bir token ile account_id API'den bulunabilir mi?
**Cevap: Hayır.** (31.10.2026 tarihli resmi doküman + OpenAPI şeması taraması)

## Neden
- Workers AI uçlarının tamamı hesap kapsamlı: `POST /accounts/{account_id}/ai/run/{model}` ve
  OpenAI-uyumlu `https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1` — hesapsız yol yok.
- account_id döndüren uçlar ek izin istiyor:
  - `GET /accounts` → Account Settings Read
  - `GET /memberships` → Memberships Read (wrangler da bunu kullanır)
  - `GET /zones` → Zone Read
  - `GET /user` → User Details Read (ve zaten account_id döndürmez)
- Workers AI şablonu bu izinlerin hiçbirini içermiyor.

## Çözümler
1. **Token'a izin ekle** (secret değişmez): My Profile → API Tokens → token → Edit →
   Add permission → Account → Account Settings → Read → Save.
   Sonra `GET /accounts` → `result[0].id`.
2. **Tek seferlik**: dashboard'da `Ctrl+K` → "Copy account ID" (32 karakter), panele yapıştır.
3. Panel davranışı: `/accounts` → `/memberships` sırayla denenir; ikisi de boşsa
   "elle gir" bağlantısı açılır ve değer kalıcı saklanır.

## Doğrulama
`GET /user/tokens/verify` ek izin gerektirmez — yalnız token'ın geçerliliğini söyler (account_id vermez).
