import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from compute_app.api.deps import get_esca_client

@pytest.mark.asyncio
async def test_get_esca_client():
    with patch("compute_app.api.deps.EscaClient") as mock_esca_class:
        mock_esca = MagicMock()
        mock_esca.close = AsyncMock()
        mock_esca_class.return_value = mock_esca
        
        gen = get_esca_client()
        client = await anext(gen)
        
        assert client == mock_esca
        mock_esca_class.assert_called_once()
        
        # Trigger finally block
        try:
            await anext(gen)
        except StopAsyncIteration:
            pass
            
        mock_esca.close.assert_called_once()
