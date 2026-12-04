import { Button, Result } from 'antd'
import { useNavigate } from 'react-router-dom'
import { MSG } from '../constants/messages'

export default function NotFoundPage() {
  const navigate = useNavigate()
  return (
    <div className="standalone-result" data-page="not-found">
      <Result
        status="404"
        title="404"
        subTitle={MSG.PAGE_NOT_FOUND}
        extra={
          <Button
            type="primary"
            data-testid="not_found_home_btn"
            onClick={() => navigate('/dashboard')}
          >{MSG.TEXT_18}</Button>
        }
      />
    </div>
  )
}
