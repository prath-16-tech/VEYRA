import { AppRoutes } from './routes/AppRoutes';
import { VeyraAIChatbot } from './components/common/VeyraAIChatbot';
import { PWAInstallBanner } from './components/common/PWAInstallBanner';

function App() {
  return (
    <>
      <AppRoutes />
      <VeyraAIChatbot />
      <PWAInstallBanner />
    </>
  );
}

export default App;
