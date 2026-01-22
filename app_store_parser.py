import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
import io

st.set_page_config(page_title="App Store Reviews Parser", page_icon="📱", layout="wide")

st.title("📱 Парсер отзывов из российского App Store")
st.markdown("Получите отзывы из App Store России в формате CSV")

def parse_appstore_reviews(app_id, days=90):
    """Парсит отзывы из iTunes RSS API"""
    url = f"https://itunes.apple.com/ru/rss/customerreviews/id={app_id}/sortBy=mostRecent/json"
    cutoff_date = datetime.now() - timedelta(days=days)

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        data = response.json()

        entries = data.get('feed', {}).get('entry', [])

        if not entries or len(entries) <= 1:
            return None, "Отзывов не найдено в RSS"

        entries = entries[1:]
        reviews_data = []

        for entry in entries:
            review_date_str = entry.get('updated', {}).get('label', '')

            if review_date_str:
                try:
                    if '+' in review_date_str or review_date_str.count('-') > 2:
                        clean_date = review_date_str.split('+')[0].split('-07:00')[0].split('-08:00')[0]
                        if '.' in clean_date:
                            clean_date = clean_date.split('.')[0]
                        review_date = datetime.strptime(clean_date, '%Y-%m-%dT%H:%M:%S')
                    else:
                        review_date = datetime.strptime(review_date_str.split('.')[0], '%Y-%m-%dT%H:%M:%S')
                except:
                    continue

                if review_date >= cutoff_date:
                    reviews_data.append({
                        'review_id': entry.get('id', {}).get('label', '').split('/')[-1],
                        'date': review_date.strftime('%Y-%m-%d %H:%M:%S'),
                        'rating': entry.get('im:rating', {}).get('label', ''),
                        'title': entry.get('title', {}).get('label', ''),
                        'review_text': entry.get('content', {}).get('label', ''),
                        'author': entry.get('author', {}).get('name', {}).get('label', ''),
                        'app_version': entry.get('im:version', {}).get('label', ''),
                        'country': 'RU',
                        'developer_response': '',
                        'developer_response_date': ''
                    })

        if not reviews_data:
            return None, f"Все {len(entries)} отзывов старше {cutoff_date.strftime('%Y-%m-%d')}"

        df = pd.DataFrame(reviews_data)
        df = df.sort_values('date', ascending=False)

        return df, None

    except requests.exceptions.RequestException as e:
        return None, f"Ошибка сети: {str(e)}"
    except Exception as e:
        return None, f"Ошибка парсинга: {str(e)}"

# UI
col1, col2 = st.columns([2, 1])

with col1:
    app_id = st.text_input(
        "App ID приложения",
        value="570060128",
        help="Числовой идентификатор из URL App Store: https://apps.apple.com/ru/app/example/id123456789"
    )

with col2:
    days = st.number_input(
        "Период (дней)",
        min_value=1,
        max_value=365,
        value=90,
        help="Собрать отзывы за последние N дней"
    )

st.markdown("---")

if st.button("🚀 Запустить парсинг", type="primary", use_container_width=True):
    if not app_id or not app_id.isdigit():
        st.error("❌ Введите корректный App ID (только цифры)")
    else:
        with st.spinner(f"Парсинг отзывов для App ID: {app_id}..."):
            df, error = parse_appstore_reviews(app_id, days)

            if error:
                st.error(f"❌ {error}")
            else:
                st.success(f"✅ Успешно собрано отзывов: {len(df)}")

                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Всего отзывов", len(df))
                with col2:
                    st.metric("Первый отзыв", df['date'].min()[:10])
                with col3:
                    st.metric("Последний отзыв", df['date'].max()[:10])

                st.markdown("### 📊 Превью данных")
                st.dataframe(df.head(10), use_container_width=True)

                # Подготовка CSV для скачивания
                csv_buffer = io.StringIO()
                df.to_csv(csv_buffer, index=False, encoding='utf-8-sig')
                csv_data = csv_buffer.getvalue().encode('utf-8-sig')

                current_date = datetime.now().strftime('%Y%m%d')
                filename = f"reviews_{app_id}_{current_date}.csv"

                st.download_button(
                    label="⬇️ Скачать CSV",
                    data=csv_data,
                    file_name=filename,
                    mime="text/csv",
                    use_container_width=True
                )

st.markdown("---")
st.markdown("""
### 📝 Как использовать:
1. Найди приложение в App Store России
2. Скопируй числовой ID из URL (например: `id570060128` → `570060128`)
3. Вставь ID в поле выше и нажми "Запустить парсинг"
4. Скачай готовый CSV с отзывами

### ⚠️ Ограничения:
- RSS API отдает только ~50 последних отзывов
- Поля `developer_response` и `developer_response_date` всегда пустые (ограничение RSS)
- Регион: только Россия (RU)
""")
