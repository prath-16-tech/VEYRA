import { AppRoutes } from './routes/AppRoutes';
import { VeyraAIChatbot } from './components/common/VeyraAIChatbot';
import { CursorFX } from './components/common/CursorFX';
import { PWAInstallBanner } from './components/common/PWAInstallBanner';

function App() {
  return (
    <>
      <AppRoutes />
      <VeyraAIChatbot />
      <PWAInstallBanner />
      <CursorFX />
    </>
  );
}

export default App;
